#pragma once
#include <EpdFont.h>
#include <EpdFontFamily.h>

#include <map>

class GfxRenderer {
 public:
  unsigned bindings = 0;
  std::map<int, EpdFontFamily> fontMap;
  const std::map<int, EpdFontFamily>& getFontMap() const { return fontMap; }
  void setFilenameFallbackPreparation(void (*)(GfxRenderer&, int, const char*, uint32_t, EpdFontFamily::Style)) {}
  void clearFilenameFallbacks() { bindings = 0; }
  bool setFilenameFallback(int, int, const EpdFont* regular, const EpdFont*) {
    if (!regular) return false;
    ++bindings;
    return true;
  }
};
