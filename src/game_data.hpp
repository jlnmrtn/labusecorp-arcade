#pragma once

#include "types.hpp"

#include <array>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace vc {

// ============================================================================
// DATA-DRIVEN CONDITION & SCRIPTED ACTION PRIMITIVES
// ============================================================================
struct Condition {
    enum class Type {
        Flag,
        NotFlag,
        HasItem,
        NotHasItem,
        HasAllItems,
        HasAnyItem,
        CounterMod,
        CounterEq,
        CounterGte,
        CounterLte,
        InMode,
        NotInMode
    };

    Type type = Type::Flag;
    std::string key;
    std::vector<std::string> list;
    int intA = 0;
    int intB = 0;
};

struct Action {
    enum class Type {
        Say,
        SayMissingItems,
        AddItem,
        RemoveItem,
        SetFlag,
        IncCounter,
        PlaySfx,
        SetMusic,
        EnterScene,
        StartDialogue,
        OpenDialogueNode,
        StartDuel,
        TriggerEnding,
        TriggerHotspot,
        If
    };

    Type type = Type::Say;
    std::string speaker;
    std::string text;
    std::string prefix;
    std::string suffix;
    std::string target;      // item id, flag name, counter name, scene id, dialogue id, hotspot id
    std::string subTarget;   // dialogue node id, or item id for TriggerHotspot
    Verb verb = Verb::Use;
    bool boolVal = true;     // flag value or facingLeft
    float x = 0.0f;
    float y = 0.0f;
    bool overridePos = false;
    float duration = 0.0f;
    SfxId sfx = SfxId::Click;
    MusicTrack music = MusicTrack::Overlook;

    // For SayMissingItems
    std::vector<std::pair<std::string, std::string>> missingItems;

    // For If branching
    std::vector<Condition> when;
    std::vector<Action> thenActions;
    std::vector<Action> elseActions;
};

// ============================================================================
// ACTORS, ITEMS, TILESETS
// ============================================================================
struct ActorDef {
    std::string id;
    std::string name;
    std::string spriteFile;
    int frameW = 28;
    int frameH = 48;
    int displayW = 0;
    int displayH = 0;
    std::string portraitFile;
    Color speechColor = COL_WHITE;
    Color borderColor = COL_GOLD;
    bool portraitRight = true;

    int idleFrame = 0;
    int idleAltFrame = 0;
    float idleCyclePeriod = 4.8f;
    float idleAltThreshold = 4.0f;
    int talkFrame = 0;
    std::vector<int> walkFrames = {0};
    int duelFrame = 0;
    int duelAttackFrame = 0;
    int duelHitFrame = 0;

    int speechOffsetY = -52;
    bool hasFixedSpeechPos = false;
    int speechX = 213;
    int speechY = 72;
};

struct ItemDef {
    std::string id;
    std::string name;
    std::string iconFile;
    std::string lookDesc;
};

struct ItemCombinationDef {
    std::string itemA;
    std::string itemB;
    std::vector<Condition> when;
    std::vector<Action> actions;
};

struct TileMetaDef {
    bool solid = false;
    bool water = false;
    std::vector<int> animFrames; // 1-based tile indices
    float animFps = 4.0f;
};

struct TilesetDef {
    std::string id;
    std::string imageFile;
    int tileW = 16;
    int tileH = 16;
    int columns = 0; // 0 = auto from loaded image width / tileW
    std::map<int, TileMetaDef> tiles; // key = 1-based tile index
};

struct TileLayerDef {
    std::string name;
    std::string tilesetId;
    int width = 0;
    int height = 0;
    int offsetX = 0;
    int offsetY = 0;
    bool foreground = false; // drawn in front of actors
    bool collision = false;  // non-zero or solid-flagged tiles block walking
    std::vector<int> data;   // row-major width*height, 0 = empty, 1..N = tile index
};

// ============================================================================
// SCENES, PROPS, HOTSPOTS
// ============================================================================
struct SceneObstacleDef {
    Rect box;
    std::vector<Condition> when;
};

struct SceneActorPlacement {
    std::string actorId;
    float x = 213.0f;
    float y = 148.0f;
    bool flipH = false;
    bool drawShadow = true;
    float scaleOverride = 0.0f; // 0 = use room depth scale
    std::vector<Condition> when;

    bool isDuelOpponent = false;
    float duelBaseX = 256.0f;
    float duelY = 150.0f;
};

struct ScenePropDef {
    enum class Type {
        ItemIcon,
        Sprite,
        SparkleRing,
        RectPatch
    };

    Type type = Type::ItemIcon;
    std::string itemId;
    std::string imageFile;
    Rect rect;
    float centerX = 0.0f;
    float centerY = 0.0f;
    float radiusX = 10.0f;
    float radiusY = 6.0f;
    int count = 4;
    float speed = 2.8f;
    Color color = COL_GOLD;
    std::vector<Condition> when;
};

struct ParticleConfig {
    int count = 16;
    std::vector<Color> colors;
    bool rise = false;
    bool hasEmitter = false;
    float emitterXMin = 0.0f;
    float emitterXMax = 0.0f;
    float emitterY = 0.0f;
    float emitterChance = 0.5f;
};

struct InteractionRule {
    std::vector<Verb> verbs;          // empty = matches any verb
    std::vector<std::string> items;   // empty = matches any; "none" = no item; "any_item" = any non-empty item
    std::vector<Condition> when;
    std::vector<Action> actions;
};

struct ExitDef {
    bool enabled = false;
    std::string targetScene;
    float spawnX = 120.0f;
    float spawnY = 150.0f;
    bool facingLeft = false;
    std::string lookText;
};

struct HotspotDef {
    std::string id;
    std::string name;
    Rect box;
    int walkX = 213;
    int walkY = 148;
    Verb defaultVerb = Verb::LookAt;
    bool isExit = false;
    bool isNpc = false;
    int faceDir = 0; // -1=left, 0=auto, +1=right
    std::vector<Condition> visibleWhen;
    ExitDef exit;
    std::vector<InteractionRule> interactions;
};

struct SceneDef {
    std::string id;
    std::string title;
    MusicTrack music = MusicTrack::Overlook;
    std::string backgroundFile;
    Color backgroundColor{18, 14, 38, 255};

    int walkMinX = 20;
    int walkMaxX = 406;
    int walkMinY = 134;
    int walkMaxY = 168;
    float scaleTop = 0.90f;
    float scaleBottom = 1.05f;

    std::vector<Point> walkPoly;
    std::vector<Point> navWaypoints;
    std::vector<Rect> waterRects;
    std::vector<LightSource> lights;
    ParticleConfig particles;

    std::vector<TileLayerDef> tileLayers;
    std::vector<SceneObstacleDef> obstacles;
    std::vector<SceneActorPlacement> actors;
    std::vector<ScenePropDef> props;
    std::vector<HotspotDef> hotspots;
};

// ============================================================================
// DIALOGUES, DUELS, HINTS & UI CONFIG
// ============================================================================
struct DialogueChoiceDef {
    std::string label;
    std::string nextNode; // empty = closes dialogue
    std::vector<Condition> when;
    std::vector<Action> actions;
};

struct DialogueNodeDef {
    std::string id;
    std::vector<DialogueChoiceDef> choices;
};

struct DialogueStartRule {
    std::vector<Condition> when;
    std::vector<Action> actions;
    std::string openNode; // if non-empty, open this node after actions/speech
};

struct DialogueDef {
    std::string id;
    std::string speakerActor;
    std::string rootNode = "root";
    std::vector<DialogueStartRule> onStart;
    std::map<std::string, DialogueNodeDef> nodes;
};

struct DuelBoutDef {
    std::string insult;
    std::string correctComeback;
    std::vector<std::string> wrongComebacks;
    std::string requiresFlag; // empty = always available
};

struct DuelConfigDef {
    bool enabled = false;
    std::string opponentActor;
    std::string sceneId;
    float playerX = 196.0f;
    float playerY = 150.0f;
    float opponentX = 256.0f;
    float opponentY = 150.0f;
    int winScore = 3;
    int loseScore = -2;
    MusicTrack music = MusicTrack::Duel;
    MusicTrack returnMusic = MusicTrack::Pier;
    bool showSwords = true;

    std::vector<DuelBoutDef> bouts;
    std::string fallbackWrongComeback = "Uh... your boots are slightly scuffed!";
    std::vector<std::string> hitSpeech;
    std::vector<std::string> missSpeech;
    std::vector<std::string> winSpeech;
    std::vector<std::string> loseSpeech;
    std::vector<Action> onWinActions;
    std::vector<Action> onLoseActions;
};

struct HintRule {
    std::vector<Condition> when;
    std::string speaker;
    std::string text;
};

struct TitleScreenConfig {
    std::string backgroundFile;
    int waterShimmerYStart = 0;
    int waterShimmerYEnd = 0;
    std::string eyebrow;
    std::string title = "ADVENTURE ENGINE";
    std::string subtitle;
    std::string tagline;
    std::string prompt = "PRESS [A] OR CLICK TO PLAY";
    std::string controlsHint = "SWITCH: L-STICK + A/B/X/Y + TOUCH  |  MAC: MOUSE + F2 CRT + M MUTE";
    std::vector<Action> onStartActions;
};

struct EndingScreenConfig {
    std::string backgroundFile;
    std::string leftPortraitActor;
    std::string rightPortraitActor;
    std::string centerSymbol = "<3";
    std::string title = "THE END!";
    std::string body = "Adventure complete!";
    std::string prompt = "PRESS [A] OR CLICK FOR TITLE";
};

struct UiTextConfig {
    std::array<std::string, static_cast<size_t>(Verb::Count)> verbLabels;
    std::string prepGive = " to ";
    std::string prepUse = " with ";
    std::string progressLabel = "GOALS";
    int progressTotal = 0;
    std::vector<std::string> progressFlags;
    std::string hintButtonLabel = "HINT";
    std::string hintHoverText = "Ask for a hint";
    std::string dialoguePrompt = "Choose your reply (D-Pad / Click / 1-4)";
    std::string duelPromptChoose = "INSULT DUEL! Pick your sharpest comeback!";
    std::string duelPromptWait = "En garde! Steel and wit collide!";
    std::string duelContinuePrompt = "Click / Press [A] or Space to continue...";
    std::string duelHeader = "INSULT SWORD DUEL";
    std::string pauseTitle = "PAUSED";
    std::string pauseResume = "RESUME";
    std::string pauseQuit = "QUIT";
    std::string pauseSave = "SAVE";
    std::string pauseLoad = "LOAD";
    std::string titleContinue = "CONTINUE";
    std::string titleNewGame = "NEW GAME";
    std::string toastSaved = "Game saved!";
    std::string toastLoaded = "Game loaded!";
    std::string toastNoSave = "No save file found.";
    std::string pauseSwitchHeader = "NINTENDO SWITCH CONTROLS:";
    std::vector<std::string> pauseSwitchLines;
    std::string pauseDesktopHeader = "DESKTOP CONTROLS:";
    std::vector<std::string> pauseDesktopLines;

    UiTextConfig() {
        for (size_t i = 0; i < static_cast<size_t>(Verb::Count); ++i) {
            verbLabels[i] = defaultVerbName(static_cast<Verb>(i));
        }
        pauseSwitchLines = {
            "L-Stick / Touch: Move Cursor & Tap",
            "[A] Primary Action  [B] Cancel / Default",
            "[X] Look  [Y] Talk  D-Pad: Verbs",
            "[L]/[R] Items  [ZL]/[-] CRT  [ZR] Audio"
        };
        pauseDesktopLines = {
            "Left/Right Click | 1-4 Choices | H Hint",
            "F2 CRT | M Mute | Esc Resume | Q Quit"
        };
    }
};

struct DefaultResponsesConfig {
    std::string defaultAction = "Nothing happens.";
    std::string defaultCombine = "Those two don't seem to go together.";
    std::string defaultExitItem = "I'd rather just walk through there.";
    std::string defaultExitClose = "Better leave it open.";
    std::string defaultExitPickup = "I can't carry an entire doorway.";
    std::string defaultExitTalk = "Talking to exits rarely opens them.";
    std::string defaultHint = "Look around closely and try talking to everyone.";
};

struct GamePack {
    std::string rootDir;
    std::string id;
    std::string windowTitle = "Adventure Engine";
    std::string playerActorId;
    std::string startSceneId;
    float startSpawnX = 120.0f;
    float startSpawnY = 152.0f;
    bool startFacingLeft = false;
    MusicTrack titleMusic = MusicTrack::Title;
    MusicTrack victoryMusic = MusicTrack::Victory;

    TitleScreenConfig titleScreen;
    EndingScreenConfig endingScreen;
    UiTextConfig ui;
    DefaultResponsesConfig defaults;

    std::vector<std::string> sceneOrder;
    std::map<std::string, SceneDef> scenes;
    std::map<std::string, ActorDef> actors;
    std::map<std::string, ItemDef> items;
    std::vector<ItemCombinationDef> combinations;
    std::map<std::string, TilesetDef> tilesets;
    std::map<std::string, DialogueDef> dialogues;
    DuelConfigDef duel;
    std::vector<HintRule> hints;

    std::string resolvePath(const std::string& rel) const;
    std::string resolveAssetPath(const std::string& rel) const;
};

bool loadGamePack(const std::string& rootDir, GamePack& outPack, std::string& errorOut);

} // namespace vc
