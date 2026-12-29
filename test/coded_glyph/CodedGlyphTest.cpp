#include <gtest/gtest.h>

#include "CodedGlyph.h"
#include "EpdFont.h"
#include "builtinFonts/cjk_ui.h"

namespace {
uint32_t crc32(uint32_t crc, const uint8_t* data, const size_t size) {
  for (size_t i = 0; i < size; i++) {
    crc ^= data[i];
    for (int bit = 0; bit < 8; bit++) crc = (crc >> 1) ^ (0xEDB88320u & -(crc & 1));
  }
  return crc;
}

struct Expected {
  const EpdFontData* data;
  uint32_t crc;
};
}  // namespace

// The checksums cover the uncompressed glyphs these replaced, so the drawn
// pixels are unchanged. Regenerating the fonts from new sources changes them.
TEST(CodedGlyphTest, ChineseUiGlyphsDecodeToTheOriginalPixels) {
  for (const Expected& expected :
       {Expected{&cjk_ui_8, 0xBD8BEF48u}, Expected{&cjk_ui_10, 0x4DCC371Bu}, Expected{&cjk_ui_12, 0x70A52E8Eu}}) {
    const EpdFont font(expected.data);
    uint32_t crc = ~0u;
    int glyphs = 0;
    for (uint32_t cp = 1; cp < 0x11000; cp++) {
      EpdGlyph storage;
      const EpdGlyph* glyph = font.findGlyph(storage, cp);
      ASSERT_EQ(glyph != nullptr, font.hasCodepoint(cp));
      if (!glyph) continue;
      uint8_t bitmap[codedGlyph::kMaxBitmapBytes];
      ASSERT_LE(glyph->dataLength, sizeof(bitmap));
      ASSERT_TRUE(codedGlyph::decode(expected.data->bitmap + glyph->dataOffset, expected.data->codedBitmapModel,
                                     glyph->width, glyph->height, bitmap));
      crc = crc32(crc, bitmap, glyph->dataLength);
      glyphs++;
    }
    EXPECT_EQ(glyphs, 3827);
    EXPECT_EQ(~crc, expected.crc);
  }
}

TEST(CodedGlyphTest, RefusesGlyphsBeyondItsLimits) {
  uint8_t bitmap[codedGlyph::kMaxBitmapBytes];
  const auto decodes = [&](const int width, const int height) {
    return codedGlyph::decode(cjk_ui_12.bitmap, cjk_ui_12.codedBitmapModel, width, height, bitmap);
  };
  EXPECT_FALSE(decodes(codedGlyph::kMaxWidth + 1, 4));
  EXPECT_FALSE(decodes(codedGlyph::kMaxWidth, 60));
  EXPECT_FALSE(decodes(-1, 4));
  EXPECT_TRUE(decodes(codedGlyph::kMaxWidth, 50));
}
