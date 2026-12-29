#pragma once

// PlatformIO shares immutable generated tables. Standalone/host builds can
// use the original face headers, which also remain the input to the font IDs.
#ifdef CROSSINK_SHARED_BUILTIN_FONT_TABLES
#include <BuiltinFontsShared.generated.h>
#else
#include <builtinFonts/all_faces.h>
#endif

// Chinese glyphs for the UI fonts, attached as a per-glyph fallback. Builds
// with bitmap reading fonts have no flash to spare, so they share 10 pt glyphs.
#include <builtinFonts/cjk_ui.h>
