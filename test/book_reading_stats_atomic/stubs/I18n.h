#pragma once

inline constexpr int STR_STATS_LESS_THAN_MIN = 0;
inline constexpr int STR_DURATION_MINUTES_FORMAT = 2;
inline constexpr int STR_DURATION_HOURS_MINUTES_FORMAT = 3;
inline constexpr int STR_DURATION_LESS_THAN_MINUTE_SHORT = 4;
inline constexpr int STR_DURATION_MINUTES_SHORT_FORMAT = 5;
inline constexpr int STR_DURATION_HOURS_SHORT_FORMAT = 6;
inline constexpr int STR_DURATION_HOURS_MINUTES_SHORT_FORMAT = 7;
inline const char* testMinutesFormat = "%lum";
inline const char* testHoursMinutesFormat = "%luh %lum";
inline const char* tr(const int id) {
  switch (id) {
    case STR_DURATION_MINUTES_FORMAT:
      return testMinutesFormat;
    case STR_DURATION_HOURS_MINUTES_FORMAT:
      return testHoursMinutesFormat;
    case STR_DURATION_LESS_THAN_MINUTE_SHORT:
      return "<1m";
    case STR_DURATION_MINUTES_SHORT_FORMAT:
      return "%lum";
    case STR_DURATION_HOURS_SHORT_FORMAT:
      return "%luh";
    case STR_DURATION_HOURS_MINUTES_SHORT_FORMAT:
      return "%luh %lum";
    default:
      return "< 1m";
  }
}
