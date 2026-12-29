#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace vc {

constexpr int VIRTUAL_W = 426;
constexpr int VIRTUAL_H = 240;
constexpr int SCENE_H   = 174;
constexpr int SENTENCE_Y = 174;
constexpr int SENTENCE_H = 12;
constexpr int PANEL_Y   = 186;
constexpr int PANEL_H   = 54;

enum class ScreenMode {
    Title,
    Playing,
    Dialogue,
    Duel,
    Pause,
    Ending
};

enum class Verb {
    WalkTo = 0,
    Give,
    Open,
    Close,
    PickUp,
    LookAt,
    TalkTo,
    Use,
    Push,
    Pull,
    Count
};

enum class SfxId {
    Hover,
    Click,
    Step,
    Pickup,
    Talk,
    Potion,
    Door,
    SwordClash,
    SwordWin,
    SwordLose,
    Fanfare,
    Rimshot,
    Splash
};

enum class MusicTrack {
    Title = 0,
    Overlook,
    Tavern,
    Voodoo,
    Pier,
    Duel,
    Victory,
    NoirTitle,
    NoirAlley,
    NoirLounge,
    NoirBureau,
    NoirCyber,
    NoirDuel,
    NoirVictory
};

struct Color {
    uint8_t r, g, b, a;
};

constexpr Color COL_WHITE       {255, 250, 238, 255};
constexpr Color COL_JULIAN      {255, 248, 224, 255};
constexpr Color COL_SCARLETT    {255, 138, 168, 255};
constexpr Color COL_ISOLDE      {198, 152, 255, 255};
constexpr Color COL_LORENZO     {255, 214, 108, 255};
constexpr Color COL_PARROT      {102, 240, 222, 255};
constexpr Color COL_NARRATOR    {190, 210, 245, 255};
constexpr Color COL_GOLD        {244, 198, 92,  255};
constexpr Color COL_ROSE        {238, 96,  136, 255};
constexpr Color COL_DIM         {142, 128, 168, 255};

struct Rect {
    int x = 0;
    int y = 0;
    int w = 0;
    int h = 0;

    bool contains(int px, int py) const {
        return px >= x && px < x + w && py >= y && py < y + h;
    }
};

struct Point {
    float x = 0.0f;
    float y = 0.0f;
};

struct SpeechLine {
    std::string text;
    int anchorX = 213;
    int anchorY = 80;
    Color color = COL_WHITE;
    std::string portraitActorId;
    bool portraitRight = false;
    float duration = 3.0f;
};

struct LightSource {
    float x = 0.0f;
    float y = 0.0f;
    float radius = 32.0f;
    uint8_t r = 255, g = 220, b = 140;
    float flickerAmp = 0.1f;
    float phase = 0.0f;
};

struct Particle {
    float x = 0.0f, y = 0.0f;
    float vx = 0.0f, vy = 0.0f;
    float life = 0.0f, maxLife = 3.0f;
    uint8_t r = 255, g = 220, b = 120;
    uint8_t size = 1;
};

inline const char* defaultVerbName(Verb v) {
    switch (v) {
        case Verb::WalkTo: return "Walk to";
        case Verb::Give:   return "Give";
        case Verb::Open:   return "Open";
        case Verb::Close:  return "Close";
        case Verb::PickUp: return "Pick up";
        case Verb::LookAt: return "Look at";
        case Verb::TalkTo: return "Talk to";
        case Verb::Use:    return "Use";
        case Verb::Push:   return "Push";
        case Verb::Pull:   return "Pull";
        default:           return "Walk to";
    }
}

inline const char* verbKey(Verb v) {
    switch (v) {
        case Verb::WalkTo: return "walk_to";
        case Verb::Give:   return "give";
        case Verb::Open:   return "open";
        case Verb::Close:  return "close";
        case Verb::PickUp: return "pick_up";
        case Verb::LookAt: return "look_at";
        case Verb::TalkTo: return "talk_to";
        case Verb::Use:    return "use";
        case Verb::Push:   return "push";
        case Verb::Pull:   return "pull";
        default:           return "walk_to";
    }
}

inline Verb verbFromString(const std::string& s, Verb def = Verb::LookAt) {
    if (s == "walk_to" || s == "WalkTo") return Verb::WalkTo;
    if (s == "give"    || s == "Give")   return Verb::Give;
    if (s == "open"    || s == "Open")   return Verb::Open;
    if (s == "close"   || s == "Close")  return Verb::Close;
    if (s == "pick_up" || s == "PickUp") return Verb::PickUp;
    if (s == "look_at" || s == "LookAt") return Verb::LookAt;
    if (s == "talk_to" || s == "TalkTo") return Verb::TalkTo;
    if (s == "use"     || s == "Use")    return Verb::Use;
    if (s == "push"    || s == "Push")   return Verb::Push;
    if (s == "pull"    || s == "Pull")   return Verb::Pull;
    return def;
}

inline SfxId sfxFromString(const std::string& s) {
    if (s == "hover")       return SfxId::Hover;
    if (s == "click")       return SfxId::Click;
    if (s == "step")        return SfxId::Step;
    if (s == "pickup")      return SfxId::Pickup;
    if (s == "talk")        return SfxId::Talk;
    if (s == "potion")      return SfxId::Potion;
    if (s == "door")        return SfxId::Door;
    if (s == "sword_clash") return SfxId::SwordClash;
    if (s == "sword_win")   return SfxId::SwordWin;
    if (s == "sword_lose")  return SfxId::SwordLose;
    if (s == "fanfare")     return SfxId::Fanfare;
    if (s == "rimshot")     return SfxId::Rimshot;
    if (s == "splash")      return SfxId::Splash;
    return SfxId::Click;
}

inline MusicTrack musicFromString(const std::string& s) {
    if (s == "title")        return MusicTrack::Title;
    if (s == "overlook")     return MusicTrack::Overlook;
    if (s == "tavern")       return MusicTrack::Tavern;
    if (s == "voodoo")       return MusicTrack::Voodoo;
    if (s == "pier")         return MusicTrack::Pier;
    if (s == "duel")         return MusicTrack::Duel;
    if (s == "victory")      return MusicTrack::Victory;
    if (s == "noir_title")   return MusicTrack::NoirTitle;
    if (s == "noir_alley")   return MusicTrack::NoirAlley;
    if (s == "noir_lounge")  return MusicTrack::NoirLounge;
    if (s == "noir_bureau")  return MusicTrack::NoirBureau;
    if (s == "noir_cyber")   return MusicTrack::NoirCyber;
    if (s == "noir_duel")    return MusicTrack::NoirDuel;
    if (s == "noir_victory") return MusicTrack::NoirVictory;
    return MusicTrack::Overlook;
}

inline std::string defaultGameRoot() {
#ifdef __SWITCH__
    return "romfs:";
#else
    return "romfs";
#endif
}

} // namespace vc
