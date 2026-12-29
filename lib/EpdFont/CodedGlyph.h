#pragma once

#include <cstddef>
#include <cstdint>

// Lossless coding for built-in one-bit glyph bitmaps that are too large to keep
// raw in flash (the Chinese UI glyphs). Each glyph is coded on its own, so only
// the character being drawn is ever decoded.
//
// Every pixel is predicted from 12 neighbours that were already decoded, using
// a fixed probability table shared by all sizes, and stored with a range coder.
// lib/EpdFont/scripts/cjk_ui_pack.py is the encoder and must match.
// The constants avoid upper case: the board flags define a MAX_WIDTH macro.
namespace codedGlyph {

constexpr size_t kModelSize = 4096;      // one probability per 12-pixel context
constexpr int kMaxWidth = 30;            // a row plus its margin fits 32 bits
constexpr size_t kMaxBitmapBytes = 192;  // decoded, one bit per pixel, rows not padded
constexpr size_t kReadAhead = 4;         // bytes the decoder may read past a glyph

// Writes the glyph as (width * height + 7) / 8 bytes, most significant bit
// first. Returns false when the glyph does not fit the limits above.
inline bool decode(const uint8_t* coded, const uint8_t* model, const int width, const int height, uint8_t* out) {
  if (width < 0 || height < 0 || width > kMaxWidth || size_t(width * height + 7) / 8 > kMaxBitmapBytes) return false;

  uint32_t range = 0xFFFFFFFFu;
  uint32_t code = 0;
  for (int i = 0; i < 4; ++i) code = (code << 8) | *coded++;

  // Rows are kept with two empty columns on the right, so neighbours beyond
  // either edge read as blank.
  uint32_t row1 = 0, row2 = 0, row3 = 0;
  uint8_t pending = 0;
  int bits = 0;
  for (int y = 0; y < height; ++y) {
    uint32_t row = 0;
    for (int x = 0; x < width; ++x) {
      const int shift = width - 1 - x;
      const uint32_t context = ((row & 7) << 9) | (((row1 >> shift) & 31) << 4) | (((row2 >> (shift + 1)) & 7) << 1) |
                               ((row3 >> (shift + 2)) & 1);
      const uint32_t bound = (range >> 8) * model[context];
      const bool black = code < bound;
      if (black) {
        range = bound;
      } else {
        code -= bound;
        range -= bound;
      }
      while (range < (1u << 24)) {
        code = (code << 8) | *coded++;
        range <<= 8;
      }
      row = (row << 1) | black;
      pending = static_cast<uint8_t>((pending << 1) | black);
      if (++bits == 8) {
        *out++ = pending;
        bits = 0;
      }
    }
    row3 = row2;
    row2 = row1;
    row1 = row << 2;
  }
  if (bits) *out = static_cast<uint8_t>(pending << (8 - bits));
  return true;
}

}  // namespace codedGlyph
