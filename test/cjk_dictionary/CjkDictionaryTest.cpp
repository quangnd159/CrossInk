// Host tests for the Mandarin pack bridge and segmenter, run against a tiny pack
// built by tools/dict_convert/convert_jmdict.py from fixture-src/ (see README).
#include <gtest/gtest.h>

#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "CjkDictionary.h"
#include "CjkSegmenter.h"
#include "DictIndex.h"
#include "HalStorage.h"

namespace fs = std::filesystem;

namespace {

class CjkDictionaryTest : public ::testing::Test {
 protected:
  fs::path root;

  void SetUp() override {
    root = fs::temp_directory_path() / ("cjkdict-" + std::to_string(::testing::UnitTest::GetInstance()->random_seed()) +
                                        "-" + ::testing::UnitTest::GetInstance()->current_test_info()->name());
    fs::remove_all(root);
    fs::create_directories(root / "dictionaries");
    fs::copy(fs::path(CJK_TEST_FIXTURE_DIR) / "zh", root / "dictionaries" / "zh", fs::copy_options::recursive);
    halStorageRoot() = root.string();
    CjkDictionary::releaseCaches();
  }

  void TearDown() override {
    CjkDictionary::releaseCaches();
    fs::remove_all(root);
  }

  std::string entryHtml(const DictLocation& loc) {
    EXPECT_TRUE(loc.html);
    return loc.html ? loc.html->substr(loc.offset, loc.size) : std::string();
  }

  std::vector<int> segment(const std::string& text) {
    std::vector<uint16_t> byteAt;
    for (size_t i = 0; i < text.size(); i++) {
      if ((static_cast<unsigned char>(text[i]) & 0xC0) != 0x80) byteAt.push_back(static_cast<uint16_t>(i));
    }
    const int cells = static_cast<int>(byteAt.size());
    byteAt.push_back(static_cast<uint16_t>(text.size()));
    std::vector<uint8_t> lens(static_cast<size_t>(cells));
    CjkSegmenter seg;
    EXPECT_TRUE(seg.segmentCells(text, byteAt.data(), cells, lens.data()));
    return {lens.begin(), lens.end()};
  }
};

TEST_F(CjkDictionaryTest, DetectsInstalledPack) { EXPECT_TRUE(CjkDictionary::available()); }

TEST_F(CjkDictionaryTest, AbsentPackDisablesLookup) {
  fs::remove_all(root / "dictionaries");
  CjkDictionary::releaseCaches();
  EXPECT_FALSE(CjkDictionary::available());
  EXPECT_FALSE(CjkDictionary::locate("银行").found);
}

TEST_F(CjkDictionaryTest, WantsOnlyHanText) {
  EXPECT_TRUE(CjkDictionary::wantsWord("银行"));
  EXPECT_TRUE(CjkDictionary::wantsWord("ATM机"));
  EXPECT_FALSE(CjkDictionary::wantsWord("bank"));
  EXPECT_FALSE(CjkDictionary::wantsWord("ひらがな"));
  EXPECT_FALSE(CjkDictionary::wantsWord("한국어"));
}

TEST_F(CjkDictionaryTest, ExactLookupWritesFormattedEntry) {
  const DictLocation loc = CjkDictionary::locate("银行");
  ASSERT_TRUE(loc.found);
  EXPECT_EQ(loc.headword, "银行");
  EXPECT_EQ(loc.folderPath, "/.crosspoint/cjkdict/Mini CEDICT/entry");
  const std::string html = entryHtml(loc);
  EXPECT_NE(html.find("<b>银行</b>"), std::string::npos) << html;
  EXPECT_NE(html.find("yín háng"), std::string::npos) << html;
  EXPECT_NE(html.find("<li>bank</li>"), std::string::npos) << html;
  // The entry travels in RAM: a lookup must not write to the SD card.
  EXPECT_FALSE(fs::exists(root / ".crosspoint"));
}

// The one-pass prefix search must report exactly what one lookup per length does.
TEST_F(CjkDictionaryTest, PrefixPassMatchesSingleLookups) {
  const std::string text = "我们的银行不是学生和尚未龘銀行";
  for (size_t at = 0; at < text.size(); at += 3) {
    uint8_t priority[CjkDictionary::kMaxWordChars] = {};
    const uint8_t found = CjkDictionary::matchLengthsAt(text, at, priority);
    for (int chars = 1; chars <= CjkDictionary::kMaxWordChars && at + chars * 3u <= text.size(); chars++) {
      DictEntry entry;
      const bool hit = DictIndex::lookupExact(text.substr(at, chars * 3u).c_str(), entry, DictIndex::DICT_ALL, false);
      EXPECT_EQ((found >> (chars - 1)) & 1, hit ? 1 : 0) << at << "+" << chars;
      if (hit) EXPECT_EQ(priority[chars - 1], entry.priority) << at << "+" << chars;
    }
  }
}

TEST_F(CjkDictionaryTest, LookupsWorkAcrossSessionsOfAnOpenBook) {
  CjkDictionary::setBookOpen(true);
  for (int session = 0; session < 3; session++) {
    EXPECT_EQ(segment("我们的"), (std::vector<int>{2, 0, 1}));
    EXPECT_TRUE(CjkDictionary::locate("银行").found);
    CjkDictionary::endLookup();
  }
  // A transfer replaces the pack while the book stays open: the change must be seen.
  CjkDictionary::releaseCaches();
  fs::remove_all(root / "dictionaries" / "zh");
  EXPECT_FALSE(CjkDictionary::available());
  CjkDictionary::setBookOpen(false);
}

TEST_F(CjkDictionaryTest, FailedOpenIsReportedAndRetried) {
  CjkDictionary::setBookOpen(true);
  ASSERT_TRUE(CjkDictionary::available());
  Storage.failReads = true;
  const DictLocation failed = CjkDictionary::locate("银行");
  Storage.failReads = false;
  EXPECT_FALSE(failed.found);
  EXPECT_TRUE(failed.readError);
  CjkDictionary::endLookup();
  EXPECT_TRUE(CjkDictionary::locate("银行").found);
  CjkDictionary::setBookOpen(false);
}

// An updated pack can have as many headwords as the one the device cached its
// coarse index (vocab.spc) for. Every word of the new pack must still be found.
TEST_F(CjkDictionaryTest, CoarseIndexOfAnEarlierPackIsRebuilt) {
  constexpr int kWords = 9000;  // enough checkpoints for brackets of more than one
  constexpr size_t kStride = 48;
  const fs::path pack = root / "dictionaries" / "zh";
  const auto word = [](const int i) {
    char text[16];
    std::snprintf(text, sizeof(text), "w%06d", i);
    return std::string(text);
  };
  const auto install = [&](const int first) {
    CjkDictionary::releaseCaches();
    std::string idx, keys;
    for (int i = 0; i < kWords; i++) {
      DictIndexRecord record{};
      const std::string text = word(first + i * 3);
      std::memcpy(record.headword, text.data(), text.size());
      if (i % kStride == 0) keys.append(record.headword, sizeof(record.headword));
      idx.append(reinterpret_cast<const char*>(&record), sizeof(record));
    }
    const uint32_t header[6] = {1, kStride, kWords,
                                static_cast<uint32_t>(keys.size() / sizeof(DictIndexRecord::headword))};
    std::ofstream(pack / "vocab.idx", std::ios::binary) << idx;
    std::ofstream(pack / "vocab.spx", std::ios::binary)
        << std::string("CPSPX1\0\0", 8) << std::string(reinterpret_cast<const char*>(header), sizeof(header)) << keys;
  };
  const auto expectAllFound = [&](const int first) {
    DictEntry entry;
    int missing = 0;
    for (int i = 0; i < kWords; i++) {
      missing += !DictIndex::lookupExact(word(first + i * 3).c_str(), entry, DictIndex::DICT_JMDICT, false);
    }
    EXPECT_EQ(missing, 0);
    EXPECT_FALSE(DictIndex::lookupExact(word(first + 1).c_str(), entry, DictIndex::DICT_JMDICT, false));
  };
  const auto sidecar = [&] {
    std::ifstream in(pack / "vocab.spc", std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), {});
  };

  ASSERT_TRUE(CjkDictionary::available());
  CjkDictionary::locate("银行");  // selects the zh folder
  install(5000);
  expectAllFound(5000);
  const std::string earlier = sidecar();
  ASSERT_FALSE(earlier.empty());
  install(5400);
  expectAllFound(5400);
  EXPECT_TRUE(sidecar() != earlier);
}

TEST_F(CjkDictionaryTest, MultipleReadingsAreAllShown) {
  const DictLocation loc = CjkDictionary::locate("行");
  ASSERT_TRUE(loc.found);
  const std::string html = entryHtml(loc);
  EXPECT_NE(html.find("háng"), std::string::npos) << html;
  EXPECT_NE(html.find("xíng"), std::string::npos) << html;
}

TEST_F(CjkDictionaryTest, TraditionalFormFindsTheSameEntry) {
  const DictLocation loc = CjkDictionary::locate("銀行");
  ASSERT_TRUE(loc.found);
  EXPECT_NE(entryHtml(loc).find("<li>bank</li>"), std::string::npos);
}

TEST_F(CjkDictionaryTest, SelectionThatIsNoWordIsNotFoundByDefault) {
  const DictLocation loc = CjkDictionary::locate("我们的");
  EXPECT_FALSE(loc.found);
  EXPECT_FALSE(loc.readError);
}

TEST_F(CjkDictionaryTest, FallsBackToLongestPrefixWithNotice) {
  const DictLocation loc = CjkDictionary::locate("我们的", nullptr, "\"%s\" missing, showing %s:");
  ASSERT_TRUE(loc.found);
  EXPECT_EQ(loc.headword, "我们");
  EXPECT_EQ(entryHtml(loc).rfind("<p><i>\"我们的\" missing, showing 我们:</i></p><p><b>我们</b>", 0), 0u)
      << entryHtml(loc);
}

TEST_F(CjkDictionaryTest, NoticeKeepsAllOfALongSelection) {
  std::string selection = "我们的";
  for (int i = 0; i < 100; i++) selection += "银";
  const DictLocation loc = CjkDictionary::locate(selection, nullptr, "%s: %s");
  ASSERT_TRUE(loc.found);
  EXPECT_EQ(entryHtml(loc).rfind("<p><i>" + selection + ": 我们</i></p>", 0), 0u);
}

TEST_F(CjkDictionaryTest, ExactMatchCarriesNoNotice) {
  const DictLocation loc = CjkDictionary::locate("我们", nullptr, "%s %s");
  ASSERT_TRUE(loc.found);
  EXPECT_EQ(entryHtml(loc).rfind("<p><b>我们</b>", 0), 0u) << entryHtml(loc);
}

TEST_F(CjkDictionaryTest, UnknownWordIsNotFound) {
  const DictLocation loc = CjkDictionary::locate("龘");
  EXPECT_FALSE(loc.found);
  EXPECT_FALSE(loc.readError);
}

TEST_F(CjkDictionaryTest, SegmentsByFrequencyNotLongestMatch) {
  // 和尚 (monk) is a word, but 和 + 尚未 ("and not yet") is the likelier reading.
  EXPECT_EQ(segment("和尚未"), (std::vector<int>{1, 2, 0}));
}

TEST_F(CjkDictionaryTest, SegmentsCommonWords) {
  EXPECT_EQ(segment("我们的"), (std::vector<int>{2, 0, 1}));
  EXPECT_EQ(segment("不是学生"), (std::vector<int>{2, 0, 2, 0}));
  EXPECT_EQ(segment("银行"), (std::vector<int>{2, 0}));
}

TEST_F(CjkDictionaryTest, UnknownCharactersStayAlone) {
  EXPECT_EQ(segment("龘银行龘"), (std::vector<int>{1, 2, 0, 1}));
}

TEST_F(CjkDictionaryTest, LongRunsSegmentAcrossChunks) {
  std::string text;
  for (int i = 0; i < 20; i++) text += "学生";  // 40 cells: spans the 32-cell chunk
  const auto lens = segment(text);
  ASSERT_EQ(lens.size(), 40u);
  for (size_t i = 0; i < lens.size(); i += 2) {
    EXPECT_EQ(lens[i], 2) << i;
    EXPECT_EQ(lens[i + 1], 0) << i;
  }
}

TEST_F(CjkDictionaryTest, ChunkEdgeSplitsLikeTheMiddleOfARun) {
  // 和尚未 straddles the 32-cell chunk edge (cells 30-32). Scored alone, the
  // chunk would end on 和尚 and leave 未; with the rest of the run it is 和 + 尚未.
  std::string text;
  for (int i = 0; i < 15; i++) text += "学生";
  text += "和尚未";
  const auto lens = segment(text);
  ASSERT_EQ(lens.size(), 33u);
  EXPECT_EQ(std::vector<int>(lens.begin() + 30, lens.end()), (std::vector<int>{1, 2, 0}));
}

TEST(CjkDictionaryFormat, EscapesMarkupAndStructuresEntry) {
  const std::string html = CjkDictionary::formatEntryHtml(
      "你好", "【nǐ hǎo】\n[HSK 1]\n→ 你好 / 你好\n• hello <greeting>\n• hi\n你好吗？\nHow are you?");
  EXPECT_EQ(html,
            "<p><b>你好</b>  nǐ hǎo  <small>HSK 1</small></p><p><i>→ 你好 / 你好</i><br/></p>"
            "<ol><li>hello &lt;greeting&gt;</li><li>hi</li></ol>"
            "<blockquote>你好吗？<br/>How are you?<br/></blockquote>");
}

TEST(CjkDictionaryFormat, SeparatesMergedEntries) {
  const std::string html = CjkDictionary::formatEntryHtml("行", "【háng】\n• row\n\n---\n【xíng】\n• to walk");
  EXPECT_NE(html.find("háng</p><ol><li>row</li></ol><p></p><p><b>行</b>  xíng"), std::string::npos) << html;
}

}  // namespace

TEST(CjkDictionaryFormat, VocabRowUsesFirstEntryAndCleansFields) {
  const std::string row = CjkDictionary::formatVocabRow(
      "行", "【xíng】\n[HSK 1]\n• to walk\n• to go\n• OK\n• capable\n例句\n\n---\n【háng】\n• row", "我们<b>行</b>吗？",
      "Book\tTitle");
  EXPECT_EQ(row, "行\txíng\tto walk; to go; OK\t我们<b>行</b>吗？\tBook Title\tHSK 1");
}

TEST(CjkDictionaryFormat, VocabRowToleratesMissingParts) {
  EXPECT_EQ(CjkDictionary::formatVocabRow("们", "• plural marker", "", ""), "们\t\tplural marker\t\t\t");
}
