#include <gtest/gtest.h>

#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

#include "DictHtmlRenderer.h"
#include "HalStorage.h"

namespace fs = std::filesystem;

namespace {
struct Spans {
  std::vector<std::string> items;
  static void add(void* ctx, const StyledSpan& span) {
    std::string item = span.text ? span.text : "";
    item += "|" + std::to_string(span.bold) + std::to_string(span.italic) + std::to_string(span.newlineBefore);
    static_cast<Spans*>(ctx)->items.push_back(item);
  }
  DictHtmlRenderer::SpanSink sink() { return {this, &Spans::add}; }
};
}  // namespace

// Pack definitions render from RAM. They must look exactly like the same
// entry read from a .dict file, including entries longer than a read chunk.
TEST(DictHtmlRendererTest, MemoryAndFileRenderTheSameSpans) {
  const auto root = fs::temp_directory_path() / "crossink-dict-html-test";
  fs::remove_all(root);
  fs::create_directories(root);
  halStorageRoot() = root.string();

  std::string longEntry = "<b>\xE8\x80\x81\xE5\xB8\x88</b><br/>";
  for (int i = 0; i < 80; i++) longEntry += "<i>sense " + std::to_string(i) + "</i> teacher &amp; master<br/>";
  for (const std::string& html :
       {std::string("<b>\xE9\x93\xB6\xE8\xA1\x8C</b> y\xC3\xADnh\xC3\xA1ng<br/>bank"), longEntry}) {
    const std::string prefix = "unrelated entry";
    std::ofstream(root / "entry.dict", std::ios::binary) << prefix << html << "following entry";
    DictHtmlRenderer renderer;
    Spans fromFile, fromMemory;
    ASSERT_TRUE(renderer.renderFromFileStreaming("/entry.dict", prefix.size(), html.size(), fromFile.sink()));
    ASSERT_TRUE(renderer.renderFromMemoryStreaming(html.data(), html.size(), fromMemory.sink()));
    ASSERT_FALSE(fromFile.items.empty());
    EXPECT_EQ(fromFile.items, fromMemory.items);
    Spans plainFile, plainMemory;
    ASSERT_TRUE(renderer.renderPlainTextFromFileStreaming("/entry.dict", prefix.size(), html.size(), plainFile.sink()));
    ASSERT_TRUE(renderer.renderPlainTextFromMemoryStreaming(html.data(), html.size(), plainMemory.sink()));
    ASSERT_FALSE(plainFile.items.empty());
    EXPECT_EQ(plainFile.items, plainMemory.items);
  }
  fs::remove_all(root);
}
