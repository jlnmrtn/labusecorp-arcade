#pragma once

#include "audio.hpp"
#include "game_data.hpp"
#include "types.hpp"
#include "vimg.hpp"

#include <SDL.h>
#include <deque>
#include <map>
#include <string>
#include <vector>

namespace vc {

class Game {
public:
    bool init(SDL_Renderer* renderer, const std::string& gameRoot = "");
    void shutdown();

    void resetNewGame();
    void update(float dt);
    void render(SDL_Renderer* renderer);

    // Input actions (unified for Switch Joy-Con, Touch, and macOS Mouse/Keyboard)
    void moveCursorTo(float vx, float vy);
    void moveCursorBy(float dx, float dy);
    void onPrimaryAction(bool fromPointer = false);
    void onSecondaryAction();
    void onQuickVerb(Verb v);
    void onCycleVerb(int delta);
    void onCycleInventory(int dir);
    void onDialogueMove(int dir);
    void onDialogueSelect(int index = -1);
    void onSkipSpeech();
    void onTogglePause();
    void onToggleCRT();
    void onToggleMute();
    void onHint();
    bool saveGame(bool silent = false);
    bool loadGame();
    bool hasSaveFile() const;
    std::string saveFilePath() const;
    void onTitleMove(int dir);
    void requestQuit() { quitRequested_ = true; }

    ScreenMode mode() const { return mode_; }
    bool crtEnabled() const { return crtEnabled_; }
    void setCrtEnabled(bool enabled) { crtEnabled_ = enabled; }
    bool isMuted() const { return audio_.isMuted(); }
    void setMuted(bool muted) { audio_.setMuted(muted); }
    bool shouldQuit() const { return quitRequested_; }
    bool isDuelAwaitingChoice() const { return mode_ == ScreenMode::Duel && duelAwaitingChoice_; }
    void reloadSaveStatus() { refreshSaveStatus(); }
    float cursorX() const { return cursorX_; }
    float cursorY() const { return cursorY_; }
    const GamePack& pack() const { return pack_; }

    // Navigation & QA/capture helpers
    void enterScene(const std::string& sceneId, float spawnX, float spawnY,
                    bool immediate = false, bool spawnFacingLeft = false);
    void debugStartDuelForCapture();
    void debugTriggerEndingForCapture();
    bool runAutomatedQaTests();

private:
    void loadAssets(SDL_Renderer* renderer);
    void preloadTexture(const std::string& relPath, SDL_Renderer* renderer);
    const VImage* getTexture(const std::string& relPath) const;
    void spawnAmbientParticles(const SceneDef& scene);

    const SceneDef* currentScene() const;
    const ActorDef* findActor(const std::string& actorId) const;
    const ItemDef* findItem(const std::string& itemId) const;
    const HotspotDef* findHotspot(const SceneDef& scene, const std::string& id) const;
    bool isHotspotVisible(const HotspotDef& hs) const;

    // Generic state & scripting engine
    bool getFlag(const std::string& name) const;
    void setFlag(const std::string& name, bool value);
    int getCounter(const std::string& name) const;
    void incCounter(const std::string& name);
    int completedProgress() const;

    bool evalCondition(const Condition& cond) const;
    bool evalConditions(const std::vector<Condition>& conds) const;
    void executeAction(const Action& act);
    void executeActions(const std::vector<Action>& acts);

    // Walkbox, obstacle & tilemap collision helpers
    bool isTileBlocked(const SceneDef& scene, float x, float y) const;
    bool isPointWalkable(const SceneDef& scene, float x, float y) const;
    Point clampToWalkable(const SceneDef& scene, float x, float y) const;
    bool isSegmentWalkable(const SceneDef& scene, Point a, Point b) const;
    float roomScaleAt(const SceneDef& scene, float y) const;

    // Interaction dispatch
    void startWalkTo(float tx, float ty, const std::string& pendingHotspot = "",
                     Verb pendingVerb = Verb::WalkTo, const std::string& pendingItem = "");
    void executeHotspotAction(const std::string& hotspotId, Verb v, const std::string& usedItem);
    void executeItemCombine(const std::string& itemA, const std::string& itemB);
    void interactInventorySlot(int slotIdx, bool secondary);

    // Dialogue & Duel
    void startDialogue(const std::string& dialogueId);
    void openDialogueNode(const std::string& dialogueId, const std::string& nodeId);
    void startDuel();
    void presentDuelRound();
    void handleDuelChoice(int idx);
    void finishDuelOutcome();

    // Speech queue helpers
    void say(const std::string& text, int x, int y, Color col,
             const std::string& portraitActorId = "", bool portraitRight = false, float dur = 0.0f);
    void sayAsActor(const std::string& actorId, const std::string& text,
                    bool overridePos = false, float ox = 0.0f, float oy = 0.0f, float dur = 0.0f);

    // Inventory helpers
    bool hasItem(const std::string& id) const;
    void addItem(const std::string& id);
    void removeItem(const std::string& id);
    const HotspotDef* hoveredHotspot() const;
    int hoveredVerbIndex() const;
    int hoveredInventoryIndex() const;
    int hoveredDialogueChoice() const;
    std::string verbLabel(Verb v) const;
    std::string buildSentence() const;

    // Rendering helpers
    void renderTitle(SDL_Renderer* r);
    void renderScene(SDL_Renderer* r);
    void renderWaterShimmer(SDL_Renderer* r, const SceneDef& scene, const VImage* bg);
    void renderTileLayers(SDL_Renderer* r, const SceneDef& scene, bool foreground);
    void renderActorsAndProps(SDL_Renderer* r, const SceneDef& scene);
    void renderLightingAndParticles(SDL_Renderer* r, const SceneDef& scene);
    void renderScummPanel(SDL_Renderer* r);
    void renderDialoguePanel(SDL_Renderer* r);
    void renderDuelOverlay(SDL_Renderer* r);
    void renderPortrait(SDL_Renderer* r, const std::string& actorId, bool rightSide);
    void renderPauseOverlay(SDL_Renderer* r);
    void renderEnding(SDL_Renderer* r);
    void renderCursor(SDL_Renderer* r);
    void renderCRT(SDL_Renderer* r);

    void refreshSaveStatus();
    void showToast(const std::string& msg, float duration = 2.2f);
    void renderToast(SDL_Renderer* r);

    GamePack pack_;
    AudioEngine audio_;
    ScreenMode mode_ = ScreenMode::Title;
    ScreenMode prePauseMode_ = ScreenMode::Playing;

    bool hasSave_ = false;
    bool autosaveEnabled_ = true;
    int titleSelectedBtn_ = 0; // 0 = Continue (when hasSave_), 1 = New Game
    std::string toastText_;
    float toastTimer_ = 0.0f;

    std::string currentSceneId_;
    std::string pendingSceneId_;
    float pendingSpawnX_ = 120.0f;
    float pendingSpawnY_ = 152.0f;
    bool pendingSpawnFacingLeft_ = false;
    float transitionAlpha_ = 0.0f;
    int transitionDir_ = 0; // 1=fading out, -1=fading in

    float time_ = 0.0f;
    bool crtEnabled_ = false;
    bool quitRequested_ = false;

    // Virtual cursor
    float cursorX_ = 213.0f;
    float cursorY_ = 110.0f;
    int lastHoveredVerb_ = -1;

    // Player state
    float playerX_ = 120.0f;
    float playerY_ = 152.0f;
    std::vector<Point> walkWaypoints_;
    bool walking_ = false;
    bool facingLeft_ = false;
    float walkAnim_ = 0.0f;
    int lastWalkCycleStep_ = -1;

    // Pending action after walk completes
    std::string pendingHotspotId_;
    Verb pendingVerb_ = Verb::WalkTo;
    std::string pendingItem_;

    // Verb & Inventory state
    Verb activeVerb_ = Verb::WalkTo;
    std::string selectedItem_;
    std::vector<std::string> inventory_;
    int invScroll_ = 0;

    // Generic Story Flags & Counters
    std::map<std::string, bool> flags_;
    std::map<std::string, int> counters_;
    std::vector<Particle> particles_;

    // Speech Queue
    std::deque<SpeechLine> speechQueue_;
    float speechTimer_ = 0.0f;
    bool afterSpeechOpenDialogue_ = false;
    std::string afterSpeechDialogue_;
    std::string afterSpeechNode_;
    bool afterSpeechStartDuel_ = false;
    bool afterSpeechTriggerEnding_ = false;

    // Branching Dialogue
    std::string activeDialogueId_;
    std::string activeNodeId_;
    std::vector<DialogueChoiceDef> activeChoices_;
    int selectedChoice_ = 0;

    // Duel state
    int duelRound_ = 0;
    int duelScore_ = 0;
    int duelOutcome_ = 0; // 0=ongoing, +1=won, -1=lost
    std::vector<std::string> duelOptions_;
    int duelCorrectIdx_ = 0;
    float duelClashTimer_ = 0.0f;
    int duelClashDir_ = 0;
    bool duelAwaitingChoice_ = false;

    // Cached textures
    SDL_Texture* glowTex_ = nullptr;
    std::map<std::string, VImage> textures_;
};

} // namespace vc
