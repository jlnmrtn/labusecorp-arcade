#include "font.hpp"
#include "game.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace vc {

static const Verb VERB_GRID[9] = {
    Verb::Give,   Verb::Open,   Verb::Close,
    Verb::PickUp, Verb::LookAt, Verb::TalkTo,
    Verb::Use,    Verb::Push,   Verb::Pull
};

static Rect verbButtonRect(int idx) {
    int col = idx % 3;
    int row = idx / 3;
    return Rect{5 + col * 55, PANEL_Y + 2 + row * 17, 53, 15};
}

static Rect hintButtonRect() {
    return Rect{173, PANEL_Y + 34, 34, 16};
}

static Rect invSlotRect(int idx) {
    int col = idx % 5;
    int row = idx / 5;
    return Rect{212 + col * 41, PANEL_Y + 3 + row * 25, 39, 23};
}

static Rect dialogueChoiceRect(int idx) {
    return Rect{8, PANEL_Y + 2 + idx * 13, VIRTUAL_W - 16, 12};
}

static Rect pauseSaveRect() {
    return Rect{116, 152, 90, 17};
}

static Rect pauseLoadRect() {
    return Rect{220, 152, 90, 17};
}

static Rect pauseResumeRect() {
    return Rect{116, 174, 90, 17};
}

static Rect pauseQuitRect() {
    return Rect{220, 174, 90, 17};
}

static Rect titleContinueRect() {
    return Rect{76, 182, 130, 22};
}

static Rect titleNewGameRect() {
    return Rect{220, 182, 130, 22};
}

static void fillRect(SDL_Renderer* r, Rect rc, uint8_t cr, uint8_t cg, uint8_t cb, uint8_t ca = 255) {
    SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
    SDL_Rect s{rc.x, rc.y, rc.w, rc.h};
    SDL_RenderFillRect(r, &s);
}

static void drawRect(SDL_Renderer* r, Rect rc, uint8_t cr, uint8_t cg, uint8_t cb, uint8_t ca = 255) {
    SDL_SetRenderDrawColor(r, cr, cg, cb, ca);
    SDL_Rect s{rc.x, rc.y, rc.w, rc.h};
    SDL_RenderDrawRect(r, &s);
}

static void drawBevelBox(SDL_Renderer* r, Rect rc, Color fill, Color hi, Color lo) {
    fillRect(r, rc, fill.r, fill.g, fill.b, fill.a);
    SDL_SetRenderDrawColor(r, hi.r, hi.g, hi.b, hi.a);
    SDL_RenderDrawLine(r, rc.x, rc.y, rc.x + rc.w - 1, rc.y);
    SDL_RenderDrawLine(r, rc.x, rc.y, rc.x, rc.y + rc.h - 1);
    SDL_SetRenderDrawColor(r, lo.r, lo.g, lo.b, lo.a);
    SDL_RenderDrawLine(r, rc.x, rc.y + rc.h - 1, rc.x + rc.w - 1, rc.y + rc.h - 1);
    SDL_RenderDrawLine(r, rc.x + rc.w - 1, rc.y, rc.x + rc.w - 1, rc.y + rc.h - 1);
}

// ============================================================================
// INIT / ASSETS / UPDATE
// ============================================================================
bool Game::init(SDL_Renderer* renderer, const std::string& gameRoot) {
    std::string root = gameRoot.empty() ? defaultGameRoot() : gameRoot;
    std::string err;
    if (!loadGamePack(root, pack_, err)) {
        std::fprintf(stderr, "[engine] ERROR loading game pack from '%s': %s\n", root.c_str(), err.c_str());
        return false;
    }

    loadAssets(renderer);
    audio_.init();
    resetNewGame();
    refreshSaveStatus();
    mode_ = ScreenMode::Title;
    audio_.setTrack(pack_.titleMusic);
    return true;
}

void Game::shutdown() {
    audio_.shutdown();
    if (glowTex_) {
        SDL_DestroyTexture(glowTex_);
        glowTex_ = nullptr;
    }
    for (auto& kv : textures_) {
        kv.second.destroy();
    }
    textures_.clear();
}

void Game::preloadTexture(const std::string& relPath, SDL_Renderer* renderer) {
    if (relPath.empty() || textures_.find(relPath) != textures_.end()) return;
    VImage img;
    if (img.loadFromFile(pack_.resolveAssetPath(relPath), renderer)) {
        textures_[relPath] = std::move(img);
    }
}

const VImage* Game::getTexture(const std::string& relPath) const {
    if (relPath.empty()) return nullptr;
    auto it = textures_.find(relPath);
    return (it != textures_.end()) ? &it->second : nullptr;
}

void Game::loadAssets(SDL_Renderer* renderer) {
    // Smooth 64x64 circular radial glow texture for candlelight & moonlight halos
    {
        constexpr int G = 64;
        std::vector<uint32_t> gpix(G * G, 0);
        for (int y = 0; y < G; ++y) {
            for (int x = 0; x < G; ++x) {
                float dx = (x + 0.5f - G * 0.5f) / (G * 0.5f);
                float dy = (y + 0.5f - G * 0.5f) / (G * 0.5f);
                float d = std::sqrt(dx * dx + dy * dy);
                float falloff = std::max(0.0f, 1.0f - d);
                float v = falloff * falloff * falloff;
                uint8_t a = static_cast<uint8_t>(std::clamp(v * 255.0f, 0.0f, 255.0f));
                gpix[y * G + x] = (static_cast<uint32_t>(a) << 24) | 0x00FFFFFFu;
            }
        }
        glowTex_ = SDL_CreateTexture(renderer, SDL_PIXELFORMAT_ABGR8888, SDL_TEXTUREACCESS_STATIC, G, G);
        if (glowTex_) {
            SDL_SetTextureBlendMode(glowTex_, SDL_BLENDMODE_ADD);
            SDL_UpdateTexture(glowTex_, nullptr, gpix.data(), G * 4);
        }
    }

    preloadTexture(pack_.titleScreen.backgroundFile, renderer);
    preloadTexture(pack_.endingScreen.backgroundFile, renderer);

    for (const auto& kv : pack_.scenes) {
        preloadTexture(kv.second.backgroundFile, renderer);
        for (const auto& p : kv.second.props) {
            preloadTexture(p.imageFile, renderer);
        }
    }
    for (const auto& kv : pack_.tilesets) {
        preloadTexture(kv.second.imageFile, renderer);
    }
    for (const auto& kv : pack_.actors) {
        preloadTexture(kv.second.spriteFile, renderer);
        preloadTexture(kv.second.portraitFile, renderer);
    }
    for (const auto& kv : pack_.items) {
        preloadTexture(kv.second.iconFile, renderer);
    }
}

void Game::resetNewGame() {
    flags_.clear();
    counters_.clear();
    inventory_.clear();
    invScroll_ = 0;
    speechQueue_.clear();
    activeChoices_.clear();
    afterSpeechOpenDialogue_ = false;
    afterSpeechStartDuel_ = false;
    afterSpeechTriggerEnding_ = false;
    duelOutcome_ = 0;
    activeVerb_ = Verb::WalkTo;
    selectedItem_.clear();
    enterScene(pack_.startSceneId, pack_.startSpawnX, pack_.startSpawnY, true, pack_.startFacingLeft);
}

void Game::spawnAmbientParticles(const SceneDef& scene) {
    particles_.clear();
    const auto& cfg = scene.particles;
    int count = std::max(0, cfg.count);
    for (int i = 0; i < count; ++i) {
        Particle p;
        p.x = static_cast<float>((i * 53 + 17) % VIRTUAL_W);
        p.y = static_cast<float>(16 + (i * 29) % (SCENE_H - 26));
        p.vx = ((i % 2 == 0) ? 1.0f : -1.0f) * (3.0f + (i % 5));
        p.vy = cfg.rise ? -(4.0f + (i % 6)) : (std::sin(i * 1.7f) * 3.0f);
        p.maxLife = 2.5f + static_cast<float>(i % 4);
        p.life = static_cast<float>(i % 3);
        p.size = (i % 4 == 0) ? 2 : 1;
        Color col = cfg.colors.empty()
            ? Color{255, 228, 136, 255}
            : cfg.colors[static_cast<size_t>(i) % cfg.colors.size()];
        p.r = col.r; p.g = col.g; p.b = col.b;
        particles_.push_back(p);
    }
}

void Game::update(float dt) {
    dt = std::min(dt, 0.05f);

    if (toastTimer_ > 0.0f) {
        toastTimer_ = std::max(0.0f, toastTimer_ - dt);
    }

    if (mode_ == ScreenMode::Pause) {
        return;
    }

    time_ += dt;

    // Scene cross-fade transition
    if (transitionDir_ != 0) {
        transitionAlpha_ += transitionDir_ * dt * 3.2f;
        if (transitionDir_ > 0 && transitionAlpha_ >= 1.0f) {
            transitionAlpha_ = 1.0f;
            enterScene(pendingSceneId_, pendingSpawnX_, pendingSpawnY_, true, pendingSpawnFacingLeft_);
            if (autosaveEnabled_ && mode_ == ScreenMode::Playing) {
                saveGame(true);
            }
            transitionDir_ = -1;
            transitionAlpha_ = 1.0f;
        } else if (transitionDir_ < 0 && transitionAlpha_ <= 0.0f) {
            transitionAlpha_ = 0.0f;
            transitionDir_ = 0;
        }
    }

    const SceneDef* sc = currentScene();

    // Update ambient particles
    for (auto& p : particles_) {
        p.life += dt;
        p.x += p.vx * dt + std::sin(time_ * 2.2f + p.y * 0.05f) * 4.0f * dt;
        p.y += p.vy * dt;
        if (p.life >= p.maxLife || p.y < 8.0f || p.x < 2.0f || p.x > VIRTUAL_W - 2.0f) {
            p.life = 0.0f;
            if (sc && sc->particles.hasEmitter && (static_cast<int>(p.x) % 2 == 0)) {
                float span = std::max(1.0f, sc->particles.emitterXMax - sc->particles.emitterXMin);
                p.x = sc->particles.emitterXMin + std::fmod(p.x * 13.0f, span);
                p.y = sc->particles.emitterY;
            } else {
                p.x = std::fmod(p.x + 137.0f, static_cast<float>(VIRTUAL_W - 12)) + 6.0f;
                p.y = static_cast<float>(SCENE_H - 18);
            }
        }
    }

    if (mode_ == ScreenMode::Title || mode_ == ScreenMode::Ending) {
        return;
    }

    if (duelClashTimer_ > 0.0f) {
        duelClashTimer_ = std::max(0.0f, duelClashTimer_ - dt);
    }

    // Speech queue progression
    if (!speechQueue_.empty()) {
        speechTimer_ -= dt;
        if (speechTimer_ <= 0.0f) {
            speechQueue_.pop_front();
            if (!speechQueue_.empty()) {
                speechTimer_ = speechQueue_.front().duration;
                audio_.playSfx(SfxId::Talk);
            } else {
                if (afterSpeechTriggerEnding_) {
                    afterSpeechTriggerEnding_ = false;
                    mode_ = ScreenMode::Ending;
                    audio_.setTrack(pack_.victoryMusic);
                    audio_.playSfx(SfxId::Fanfare);
                } else if (afterSpeechStartDuel_) {
                    afterSpeechStartDuel_ = false;
                    startDuel();
                } else if (afterSpeechOpenDialogue_) {
                    afterSpeechOpenDialogue_ = false;
                    openDialogueNode(afterSpeechDialogue_, afterSpeechNode_);
                } else if (mode_ == ScreenMode::Duel) {
                    if (duelOutcome_ != 0) {
                        finishDuelOutcome();
                    } else if (!duelAwaitingChoice_) {
                        presentDuelRound();
                    }
                }
            }
        }
    }

    // Player walking along waypoint path
    if (walking_ && mode_ == ScreenMode::Playing && transitionDir_ == 0 && sc) {
        if (walkWaypoints_.empty()) {
            walking_ = false;
        } else {
            Point wp = walkWaypoints_.front();
            float dx = wp.x - playerX_;
            float dy = wp.y - playerY_;
            float effDy = dy / 0.62f;
            float effDist = std::sqrt(dx * dx + effDy * effDy);
            float depthScale = roomScaleAt(*sc, playerY_);
            float speed = 84.0f * depthScale;

            if (effDist <= speed * dt + 1.5f) {
                playerX_ = wp.x;
                playerY_ = wp.y;
                walkWaypoints_.erase(walkWaypoints_.begin());
                if (walkWaypoints_.empty()) {
                    walking_ = false;
                    walkAnim_ = 0.0f;
                    lastWalkCycleStep_ = -1;
                    if (!pendingHotspotId_.empty()) {
                        std::string hid = pendingHotspotId_;
                        Verb pv = pendingVerb_;
                        std::string pi = pendingItem_;
                        pendingHotspotId_.clear();
                        pendingItem_.clear();
                        executeHotspotAction(hid, pv, pi);
                    }
                } else if (std::fabs(walkWaypoints_.front().x - playerX_) > 1.0f) {
                    facingLeft_ = (walkWaypoints_.front().x < playerX_);
                }
            } else {
                float step = speed * dt / effDist;
                float nextX = playerX_ + dx * step;
                float nextY = playerY_ + dy * step;
                Point safe = clampToWalkable(*sc, nextX, nextY);
                playerX_ = safe.x;
                playerY_ = safe.y;
                if (std::fabs(dx) > 0.5f) facingLeft_ = (dx < 0.0f);

                const ActorDef* pWalkDef = findActor(pack_.playerActorId);
                int walkLen = (pWalkDef && !pWalkDef->walkFrames.empty())
                    ? static_cast<int>(pWalkDef->walkFrames.size())
                    : 4;
                float walkFps = (walkLen >= 6) ? 9.6f : 7.8f;
                walkAnim_ += dt * walkFps * depthScale;
                int cycleStep = static_cast<int>(walkAnim_) % walkLen;
                if (cycleStep != lastWalkCycleStep_) {
                    lastWalkCycleStep_ = cycleStep;
                    if (cycleStep == 0 || cycleStep == walkLen / 2) {
                        audio_.playSfx(SfxId::Step);
                    }
                }
            }
        }
    }

    int hv = hoveredVerbIndex();
    if (hv != lastHoveredVerb_ && hv >= 0 && mode_ == ScreenMode::Playing) {
        audio_.playSfx(SfxId::Hover);
    }
    lastHoveredVerb_ = hv;
}

// ============================================================================
// INPUT HANDLING
// ============================================================================
void Game::moveCursorTo(float vx, float vy) {
    cursorX_ = std::clamp(vx, 0.0f, static_cast<float>(VIRTUAL_W - 1));
    cursorY_ = std::clamp(vy, 0.0f, static_cast<float>(VIRTUAL_H - 1));
    if (mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel) {
        int hc = hoveredDialogueChoice();
        if (hc >= 0) selectedChoice_ = hc;
    }
}

void Game::moveCursorBy(float dx, float dy) {
    moveCursorTo(cursorX_ + dx, cursorY_ + dy);
}

const HotspotDef* Game::hoveredHotspot() const {
    if (cursorY_ >= SCENE_H) return nullptr;
    const SceneDef* sc = currentScene();
    if (!sc) return nullptr;
    for (auto it = sc->hotspots.rbegin(); it != sc->hotspots.rend(); ++it) {
        if (isHotspotVisible(*it) && it->box.contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_))) {
            return &(*it);
        }
    }
    return nullptr;
}

int Game::hoveredVerbIndex() const {
    for (int i = 0; i < 9; ++i) {
        if (verbButtonRect(i).contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_))) {
            return i;
        }
    }
    return -1;
}

int Game::hoveredInventoryIndex() const {
    for (int i = 0; i < 10; ++i) {
        if (invSlotRect(i).contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_))) {
            int realIdx = invScroll_ + i;
            if (realIdx < static_cast<int>(inventory_.size())) return realIdx;
        }
    }
    return -1;
}

int Game::hoveredDialogueChoice() const {
    if (mode_ == ScreenMode::Duel && !duelAwaitingChoice_) return -1;
    int count = (mode_ == ScreenMode::Duel)
        ? static_cast<int>(duelOptions_.size())
        : static_cast<int>(activeChoices_.size());
    for (int i = 0; i < count && i < 4; ++i) {
        if (dialogueChoiceRect(i).contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_))) {
            return i;
        }
    }
    return -1;
}

std::string Game::verbLabel(Verb v) const {
    size_t idx = static_cast<size_t>(v);
    if (idx < pack_.ui.verbLabels.size()) return pack_.ui.verbLabels[idx];
    return defaultVerbName(v);
}

std::string Game::buildSentence() const {
    if (mode_ == ScreenMode::Dialogue) {
        return pack_.ui.dialoguePrompt;
    }
    if (mode_ == ScreenMode::Duel) {
        return duelAwaitingChoice_ ? pack_.ui.duelPromptChoose : pack_.ui.duelPromptWait;
    }

    const HotspotDef* hs = hoveredHotspot();
    int invIdx = hoveredInventoryIndex();

    if (!selectedItem_.empty()) {
        const ItemDef* sel = findItem(selectedItem_);
        std::string selName = sel ? sel->name : selectedItem_;
        std::string base = verbLabel(activeVerb_) + " " + selName;
        const std::string& prep = (activeVerb_ == Verb::Give) ? pack_.ui.prepGive : pack_.ui.prepUse;
        if (hs) return base + prep + hs->name;
        if (invIdx >= 0 && inventory_[invIdx] != selectedItem_) {
            const ItemDef* other = findItem(inventory_[invIdx]);
            return base + prep + (other ? other->name : inventory_[invIdx]);
        }
        return base + prep + "...";
    }

    if (invIdx >= 0) {
        Verb v = (activeVerb_ == Verb::WalkTo) ? Verb::Use : activeVerb_;
        const ItemDef* it = findItem(inventory_[invIdx]);
        return verbLabel(v) + " " + (it ? it->name : inventory_[invIdx]);
    }

    if (hs) {
        Verb v = (activeVerb_ == Verb::WalkTo && !hs->isExit) ? hs->defaultVerb : activeVerb_;
        return verbLabel(v) + " " + hs->name;
    }

    if (hintButtonRect().contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_))) {
        return pack_.ui.hintHoverText;
    }

    if (activeVerb_ != Verb::WalkTo) {
        return verbLabel(activeVerb_) + " ...";
    }
    const SceneDef* sc = currentScene();
    return sc ? sc->title : "";
}

void Game::onPrimaryAction(bool fromPointer) {
    if (transitionDir_ != 0) return;

    if (mode_ == ScreenMode::Title) {
        if (hasSave_) {
            int cx = static_cast<int>(cursorX_);
            int cy = static_cast<int>(cursorY_);
            bool wantContinue = (titleSelectedBtn_ == 0);
            if (fromPointer) {
                if (titleContinueRect().contains(cx, cy)) {
                    wantContinue = true;
                } else if (titleNewGameRect().contains(cx, cy)) {
                    wantContinue = false;
                } else {
                    return; // ignore stray clicks outside buttons
                }
            } else {
                if (titleContinueRect().contains(cx, cy)) wantContinue = true;
                else if (titleNewGameRect().contains(cx, cy)) wantContinue = false;
            }
            if (wantContinue && loadGame()) {
                return;
            }
        }
        audio_.playSfx(SfxId::Fanfare);
        resetNewGame();
        mode_ = ScreenMode::Playing;
        executeActions(pack_.titleScreen.onStartActions);
        return;
    }
    if (mode_ == ScreenMode::Ending) {
        audio_.playSfx(SfxId::Click);
        resetNewGame();
        refreshSaveStatus();
        mode_ = ScreenMode::Title;
        audio_.setTrack(pack_.titleMusic);
        return;
    }
    if (mode_ == ScreenMode::Pause) {
        int cx = static_cast<int>(cursorX_);
        int cy = static_cast<int>(cursorY_);
        if (pauseSaveRect().contains(cx, cy)) {
            saveGame(false);
            return;
        }
        if (pauseLoadRect().contains(cx, cy)) {
            if (hasSave_) {
                loadGame();
            } else {
                audio_.playSfx(SfxId::Hover);
                showToast(pack_.ui.toastNoSave, 2.0f);
            }
            return;
        }
        if (pauseQuitRect().contains(cx, cy)) {
            audio_.playSfx(SfxId::Click);
            quitRequested_ = true;
            return;
        }
        onTogglePause();
        return;
    }

    if (!speechQueue_.empty() && !(mode_ == ScreenMode::Duel && duelAwaitingChoice_)) {
        onSkipSpeech();
        return;
    }

    if (mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel) {
        int hc = hoveredDialogueChoice();
        if (fromPointer) {
            if (hc >= 0) {
                onDialogueSelect(hc);
            } else if (!speechQueue_.empty()) {
                onSkipSpeech();
            }
        } else {
            onDialogueSelect(hc >= 0 ? hc : selectedChoice_);
        }
        return;
    }

    if (hintButtonRect().contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_))) {
        onHint();
        return;
    }

    int hv = hoveredVerbIndex();
    if (hv >= 0) {
        activeVerb_ = VERB_GRID[hv];
        selectedItem_.clear();
        audio_.playSfx(SfxId::Click);
        return;
    }

    int invIdx = hoveredInventoryIndex();
    if (invIdx >= 0) {
        interactInventorySlot(invIdx, false);
        return;
    }

    if (cursorY_ < SCENE_H) {
        const HotspotDef* hs = hoveredHotspot();
        if (hs) {
            Verb v = activeVerb_;
            if (v == Verb::WalkTo && !hs->isExit) {
                v = hs->defaultVerb;
            }
            audio_.playSfx(SfxId::Click);
            startWalkTo(static_cast<float>(hs->walkX), static_cast<float>(hs->walkY),
                        hs->id, v, selectedItem_);
        } else {
            activeVerb_ = Verb::WalkTo;
            selectedItem_.clear();
            startWalkTo(cursorX_, cursorY_);
        }
    }
}

void Game::onSecondaryAction() {
    if (transitionDir_ != 0) return;

    if (mode_ == ScreenMode::Pause) {
        onTogglePause();
        return;
    }

    if (mode_ == ScreenMode::Duel && !duelAwaitingChoice_ && !speechQueue_.empty()) {
        onSkipSpeech();
        return;
    }
    if (mode_ != ScreenMode::Playing) return;

    if (!speechQueue_.empty()) {
        onSkipSpeech();
        return;
    }

    if (!selectedItem_.empty() || activeVerb_ != Verb::WalkTo) {
        activeVerb_ = Verb::WalkTo;
        selectedItem_.clear();
        audio_.playSfx(SfxId::Hover);
        return;
    }

    int invIdx = hoveredInventoryIndex();
    if (invIdx >= 0) {
        interactInventorySlot(invIdx, true);
        return;
    }
    const HotspotDef* hs = hoveredHotspot();
    if (hs) {
        audio_.playSfx(SfxId::Click);
        startWalkTo(static_cast<float>(hs->walkX), static_cast<float>(hs->walkY),
                    hs->id, hs->defaultVerb, "");
        return;
    }
}

void Game::interactInventorySlot(int slotIdx, bool secondary) {
    std::string item = inventory_[slotIdx];
    audio_.playSfx(SfxId::Click);

    if (secondary || activeVerb_ == Verb::LookAt) {
        const ItemDef* def = findItem(item);
        sayAsActor(pack_.playerActorId, def ? def->lookDesc : "Looks useful.");
        activeVerb_ = Verb::WalkTo;
        selectedItem_.clear();
        return;
    }

    if (selectedItem_ == item) {
        selectedItem_.clear();
        activeVerb_ = Verb::WalkTo;
        return;
    }

    if (!selectedItem_.empty()) {
        executeItemCombine(selectedItem_, item);
        return;
    }

    if (activeVerb_ == Verb::Give) {
        selectedItem_ = item;
    } else {
        activeVerb_ = Verb::Use;
        selectedItem_ = item;
    }
}

void Game::onQuickVerb(Verb v) {
    if (mode_ != ScreenMode::Playing || transitionDir_ != 0) return;
    activeVerb_ = v;
    selectedItem_.clear();
    audio_.playSfx(SfxId::Click);
}

void Game::onCycleVerb(int delta) {
    if (mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel) {
        onDialogueMove(delta > 0 ? 1 : -1);
        return;
    }
    if (mode_ != ScreenMode::Playing || transitionDir_ != 0) return;

    int cur = -1;
    for (int i = 0; i < 9; ++i) {
        if (VERB_GRID[i] == activeVerb_) { cur = i; break; }
    }
    if (cur < 0) {
        cur = (delta > 0) ? 0 : 8;
    } else {
        cur = (cur + delta + 9) % 9;
    }
    activeVerb_ = VERB_GRID[cur];
    selectedItem_.clear();
    audio_.playSfx(SfxId::Hover);
}

void Game::onCycleInventory(int dir) {
    if (mode_ != ScreenMode::Playing || transitionDir_ != 0 || inventory_.empty()) return;
    int n = static_cast<int>(inventory_.size());
    int idx = -1;
    for (int i = 0; i < n; ++i) {
        if (inventory_[i] == selectedItem_) { idx = i; break; }
    }
    if (idx < 0) {
        idx = (dir > 0) ? 0 : (n - 1);
    } else {
        idx = (idx + dir + n) % n;
    }
    if (activeVerb_ != Verb::Give) {
        activeVerb_ = Verb::Use;
    }
    selectedItem_ = inventory_[idx];
    audio_.playSfx(SfxId::Hover);
}

void Game::onDialogueMove(int dir) {
    if (mode_ != ScreenMode::Dialogue && mode_ != ScreenMode::Duel) return;
    if (mode_ == ScreenMode::Duel && !duelAwaitingChoice_) return;
    int count = (mode_ == ScreenMode::Duel)
        ? static_cast<int>(duelOptions_.size())
        : static_cast<int>(activeChoices_.size());
    if (count <= 0) return;
    selectedChoice_ = (selectedChoice_ + dir + count) % count;
    audio_.playSfx(SfxId::Hover);
}

void Game::onSkipSpeech() {
    if (!speechQueue_.empty()) {
        speechTimer_ = 0.0f;
    }
}

void Game::onTitleMove(int dir) {
    if (mode_ != ScreenMode::Title || !hasSave_) return;
    titleSelectedBtn_ = (titleSelectedBtn_ + (dir >= 0 ? 1 : 1)) % 2;
    audio_.playSfx(SfxId::Hover);
}

void Game::onTogglePause() {
    if (mode_ == ScreenMode::Pause) {
        mode_ = prePauseMode_;
        audio_.playSfx(SfxId::Click);
    } else if (mode_ == ScreenMode::Playing || mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel) {
        prePauseMode_ = mode_;
        hasSave_ = hasSaveFile();
        mode_ = ScreenMode::Pause;
        audio_.playSfx(SfxId::Click);
    }
}

void Game::onToggleCRT() {
    crtEnabled_ = !crtEnabled_;
    audio_.playSfx(SfxId::Hover);
}

void Game::onToggleMute() {
    audio_.toggleMute();
}

// ============================================================================
// RENDERING
// ============================================================================
void Game::render(SDL_Renderer* r) {
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);

    if (mode_ == ScreenMode::Title) {
        renderTitle(r);
    } else if (mode_ == ScreenMode::Ending) {
        renderEnding(r);
    } else {
        renderScene(r);
        if (mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel) {
            renderDialoguePanel(r);
        } else {
            renderScummPanel(r);
        }
        if (mode_ == ScreenMode::Duel) {
            renderDuelOverlay(r);
        }
        if (mode_ == ScreenMode::Pause) {
            renderPauseOverlay(r);
        }
    }

    if (transitionAlpha_ > 0.01f) {
        fillRect(r, {0, 0, VIRTUAL_W, VIRTUAL_H}, 8, 4, 16,
                 static_cast<uint8_t>(std::clamp(transitionAlpha_, 0.0f, 1.0f) * 255.0f));
    }

    if (toastTimer_ > 0.0f && !toastText_.empty()) {
        renderToast(r);
    }

    if (crtEnabled_) {
        renderCRT(r);
    }
    if ((mode_ != ScreenMode::Title && mode_ != ScreenMode::Ending) || (mode_ == ScreenMode::Title && hasSave_)) {
        renderCursor(r);
    }
}

void Game::renderTitle(SDL_Renderer* r) {
    const auto& ts = pack_.titleScreen;
    const VImage* bgTitle = getTexture(ts.backgroundFile);
    if (bgTitle && bgTitle->texture) {
        SDL_Rect dst{0, 0, VIRTUAL_W, VIRTUAL_H};
        SDL_RenderCopy(r, bgTitle->texture, nullptr, &dst);

        if (ts.waterShimmerYEnd > ts.waterShimmerYStart) {
            float sy = static_cast<float>(bgTitle->height) / static_cast<float>(VIRTUAL_H);
            int srcH = std::max(1, static_cast<int>(2.0f * sy + 0.5f));
            for (int y = ts.waterShimmerYStart; y < ts.waterShimmerYEnd; y += 2) {
                int dx = static_cast<int>(std::sin(time_ * 2.0f + y * 0.24f) * 1.1f);
                int sy0 = std::min(bgTitle->height - srcH, static_cast<int>(y * sy));
                SDL_Rect src{0, std::max(0, sy0), bgTitle->width, srcH};
                SDL_Rect d{dx, y, VIRTUAL_W, 2};
                SDL_RenderCopy(r, bgTitle->texture, &src, &d);
            }
        }
    } else {
        fillRect(r, {0, 0, VIRTUAL_W, VIRTUAL_H}, 18, 12, 42);
    }

    for (int i = 0; i < 24; ++i) {
        int sx = (i * 73 + 19) % VIRTUAL_W;
        int sy = 6 + (i * 31) % 72;
        float tw = 0.5f + 0.5f * std::sin(time_ * (2.0f + (i % 4)) + i * 1.3f);
        uint8_t a = static_cast<uint8_t>(90 + tw * 165);
        SDL_SetRenderDrawColor(r, 255, 246, 214, a);
        SDL_RenderDrawPoint(r, sx, sy);
        if (tw > 0.85f) {
            SDL_RenderDrawPoint(r, sx - 1, sy);
            SDL_RenderDrawPoint(r, sx + 1, sy);
            SDL_RenderDrawPoint(r, sx, sy - 1);
            SDL_RenderDrawPoint(r, sx, sy + 1);
        }
    }

    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_ADD);
    for (int i = 0; i < 14; ++i) {
        float fx = std::fmod(i * 41.0f + time_ * (8.0f + (i % 5)), static_cast<float>(VIRTUAL_W));
        float fy = 128.0f + std::sin(time_ * 1.8f + i) * 22.0f + (i % 3) * 18.0f;
        uint8_t a = static_cast<uint8_t>(110 + 90 * std::sin(time_ * 4.0f + i));
        fillRect(r, {static_cast<int>(fx), static_cast<int>(fy), 2, 2}, 255, 206, 108, a);
    }
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);

    fillRect(r, {48, 22, VIRTUAL_W - 96, 86}, 14, 6, 26, 130);
    drawRect(r, {50, 24, VIRTUAL_W - 100, 82}, 214, 162, 76, 175);
    drawRect(r, {52, 26, VIRTUAL_W - 104, 78}, 182, 62, 104, 155);

    if (!ts.eyebrow.empty()) {
        PixelFont::drawOutlined(r, VIRTUAL_W / 2, 32, ts.eyebrow, COL_GOLD, 1, true);
    }
    PixelFont::drawOutlined(r, VIRTUAL_W / 2, 46, ts.title, Color{236, 72, 118, 255}, 3, true);
    PixelFont::drawOutlined(r, VIRTUAL_W / 2, 45, ts.title, Color{255, 226, 146, 255}, 3, true);
    if (!ts.subtitle.empty()) {
        PixelFont::drawOutlined(r, VIRTUAL_W / 2, 76, ts.subtitle, COL_SCARLETT, 1, true);
    }
    if (!ts.tagline.empty()) {
        PixelFont::drawOutlined(r, VIRTUAL_W / 2, 90, ts.tagline, COL_NARRATOR, 1, true);
    }

    float pulse = 0.55f + 0.45f * std::sin(time_ * 4.2f);
    Color promptCol{255, static_cast<uint8_t>(210 + 45 * pulse), static_cast<uint8_t>(118 + 90 * pulse), 255};
    if (hasSave_) {
        int cx = static_cast<int>(cursorX_);
        int cy = static_cast<int>(cursorY_);
        Rect cRc = titleContinueRect();
        Rect nRc = titleNewGameRect();
        bool cHov = cRc.contains(cx, cy) || (!nRc.contains(cx, cy) && titleSelectedBtn_ == 0);
        bool nHov = nRc.contains(cx, cy) || (!cRc.contains(cx, cy) && titleSelectedBtn_ == 1);
        drawBevelBox(r, cRc, cHov ? Color{68, 28, 76, 225} : Color{18, 8, 32, 200},
                     cHov ? COL_GOLD : Color{168, 128, 76, 200}, Color{10, 5, 18, 255});
        drawBevelBox(r, nRc, nHov ? Color{68, 28, 76, 225} : Color{18, 8, 32, 200},
                     nHov ? COL_GOLD : Color{168, 128, 76, 200}, Color{10, 5, 18, 255});
        PixelFont::drawOutlined(r, cRc.x + cRc.w / 2, cRc.y + 7, pack_.ui.titleContinue,
                                cHov ? promptCol : COL_WHITE, 1, true);
        PixelFont::drawOutlined(r, nRc.x + nRc.w / 2, nRc.y + 7, pack_.ui.titleNewGame,
                                nHov ? promptCol : COL_WHITE, 1, true);
    } else {
        fillRect(r, {82, 182, VIRTUAL_W - 164, 22}, 18, 8, 32, 190);
        drawRect(r, {82, 182, VIRTUAL_W - 164, 22}, 238, 182, 86, 220);
        PixelFont::drawOutlined(r, VIRTUAL_W / 2, 189, ts.prompt, promptCol, 1, true);
    }

    fillRect(r, {0, 222, VIRTUAL_W, 18}, 10, 5, 20, 195);
    PixelFont::drawShadowed(r, VIRTUAL_W / 2, 227, ts.controlsHint, COL_DIM, 1, true);
}

void Game::renderScene(SDL_Renderer* r) {
    const SceneDef* sc = currentScene();
    if (!sc) {
        fillRect(r, {0, 0, VIRTUAL_W, SCENE_H}, 18, 14, 38);
        return;
    }

    // 1. Painted background (or solid color fill)
    const VImage* bg = getTexture(sc->backgroundFile);
    if (bg && bg->texture) {
        SDL_Rect dst{0, 0, VIRTUAL_W, SCENE_H};
        SDL_RenderCopy(r, bg->texture, nullptr, &dst);
        if (!sc->waterRects.empty()) {
            renderWaterShimmer(r, *sc, bg);
        }
    } else {
        fillRect(r, {0, 0, VIRTUAL_W, SCENE_H},
                 sc->backgroundColor.r, sc->backgroundColor.g, sc->backgroundColor.b, 255);
    }

    // 2. Background tilemap layers
    renderTileLayers(r, *sc, false);

    // 3. Props & Y-sorted actors
    renderActorsAndProps(r, *sc);

    // 4. Foreground tilemap layers (e.g. overhanging roofs, arches, foliage)
    renderTileLayers(r, *sc, true);

    // 5. Dynamic lighting & ambient particles
    renderLightingAndParticles(r, *sc);

    // 6. Active floating speech & portraits
    if (!speechQueue_.empty()) {
        const auto& sl = speechQueue_.front();
        int textX = sl.anchorX;
        int maxW = 214;
        if (!sl.portraitActorId.empty()) {
            renderPortrait(r, sl.portraitActorId, sl.portraitRight);
            if (!sl.portraitRight) {
                textX = std::max(textX, 198);
                maxW = 224;
            } else {
                textX = std::min(textX, VIRTUAL_W - 198);
                maxW = 224;
            }
        }
        PixelFont::drawSpeechBlock(r, textX, sl.anchorY, sl.text, sl.color, maxW);
    } else if (mode_ == ScreenMode::Dialogue) {
        renderPortrait(r, pack_.playerActorId, false);
        auto dit = pack_.dialogues.find(activeDialogueId_);
        if (dit != pack_.dialogues.end() && !dit->second.speakerActor.empty()) {
            renderPortrait(r, dit->second.speakerActor, true);
        }
    }
}

void Game::renderTileLayers(SDL_Renderer* r, const SceneDef& scene, bool foreground) {
    SDL_Rect sceneClip{0, 0, VIRTUAL_W, SCENE_H};
    SDL_RenderSetClipRect(r, &sceneClip);

    for (const auto& layer : scene.tileLayers) {
        if (layer.foreground != foreground) continue;
        if (layer.width <= 0 || layer.height <= 0 || layer.data.empty()) continue;

        auto tsIt = pack_.tilesets.find(layer.tilesetId);
        if (tsIt == pack_.tilesets.end()) continue;
        const TilesetDef& ts = tsIt->second;
        const VImage* img = getTexture(ts.imageFile);
        if (!img || !img->texture || ts.tileW <= 0 || ts.tileH <= 0) continue;

        int cols = (ts.columns > 0) ? ts.columns : std::max(1, img->width / ts.tileW);

        for (int ty = 0; ty < layer.height; ++ty) {
            int dy = layer.offsetY + ty * ts.tileH;
            if (dy >= SCENE_H || dy + ts.tileH <= 0) continue;

            for (int tx = 0; tx < layer.width; ++tx) {
                int dx = layer.offsetX + tx * ts.tileW;
                if (dx >= VIRTUAL_W || dx + ts.tileW <= 0) continue;

                size_t idx = static_cast<size_t>(ty * layer.width + tx);
                if (idx >= layer.data.size()) continue;
                int gid = layer.data[idx];
                if (gid <= 0) continue;

                int drawGid = gid;
                bool isWater = false;
                auto metaIt = ts.tiles.find(gid);
                if (metaIt != ts.tiles.end()) {
                    isWater = metaIt->second.water;
                    if (!metaIt->second.animFrames.empty()) {
                        size_t fi = static_cast<size_t>(time_ * std::max(0.1f, metaIt->second.animFps))
                                    % metaIt->second.animFrames.size();
                        drawGid = metaIt->second.animFrames[fi];
                    }
                }

                int zeroIdx = std::max(0, drawGid - 1);
                int sx = (zeroIdx % cols) * ts.tileW;
                int sy = (zeroIdx / cols) * ts.tileH;
                SDL_Rect src{sx, sy, ts.tileW, ts.tileH};
                SDL_Rect dst{dx, dy, ts.tileW, ts.tileH};
                SDL_RenderCopy(r, img->texture, &src, &dst);

                if (isWater) {
                    float phase = time_ * 2.8f + tx * 0.9f + ty * 1.4f;
                    float glow = std::max(0.0f, std::sin(phase));
                    if (glow > 0.55f) {
                        SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_ADD);
                        int spx = dx + 2 + ((tx * 7 + static_cast<int>(time_ * 4.0f)) % std::max(1, ts.tileW - 6));
                        int spy = dy + (ts.tileH / 2) + ((tx + ty) % 3) - 1;
                        fillRect(r, {spx, spy, 4, 1}, 220, 240, 255, static_cast<uint8_t>(glow * 120));
                        SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
                    }
                }
            }
        }
    }

    SDL_RenderSetClipRect(r, nullptr);
}

void Game::renderWaterShimmer(SDL_Renderer* r, const SceneDef& scene, const VImage* bg) {
    if (!bg || !bg->texture) return;

    float sx = static_cast<float>(bg->width) / static_cast<float>(VIRTUAL_W);
    float sy = static_cast<float>(bg->height) / static_cast<float>(SCENE_H);
    int srcH = std::max(1, static_cast<int>(2.0f * sy + 0.5f));

    for (const auto& wr : scene.waterRects) {
        SDL_Rect clip{wr.x, wr.y, wr.w, wr.h};
        SDL_RenderSetClipRect(r, &clip);

        for (int y = wr.y; y < wr.y + wr.h; y += 2) {
            float wave = std::sin(time_ * 2.1f + y * 0.34f);
            int dx = static_cast<int>(wave * 0.9f);
            int vx = std::max(0, wr.x - 2);
            int vw = std::min(VIRTUAL_W - vx, wr.w + 4);
            int srcX = std::clamp(static_cast<int>(vx * sx), 0, std::max(0, bg->width - 1));
            int srcW = std::clamp(static_cast<int>(vw * sx + 0.5f), 1, bg->width - srcX);
            int srcY = std::clamp(static_cast<int>(y * sy), 0, std::max(0, bg->height - srcH));
            SDL_Rect src{srcX, srcY, srcW, srcH};
            SDL_Rect dst{vx + dx, y, vw, 2};
            SDL_RenderCopy(r, bg->texture, &src, &dst);
        }

        SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_ADD);
        for (int i = 0; i < 8; ++i) {
            float phase = time_ * 3.0f + i * 1.9f + wr.x * 0.05f;
            float glow = std::max(0.0f, std::sin(phase));
            if (glow < 0.48f) continue;
            int sx = wr.x + 4 + ((i * 29 + static_cast<int>(time_ * 3.0f)) % std::max(1, wr.w - 10));
            int sy = wr.y + 3 + (i * 7) % std::max(1, wr.h - 6);
            int w = 2 + static_cast<int>(glow * 4.0f);
            fillRect(r, {sx, sy, w, 1}, 255, 236, 178, static_cast<uint8_t>(glow * 145));
        }
        SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
    }
    SDL_RenderSetClipRect(r, nullptr);
}

void Game::renderActorsAndProps(SDL_Renderer* r, const SceneDef& scene) {
    // 1. Render grounded scene props
    for (const auto& prop : scene.props) {
        if (!evalConditions(prop.when)) continue;

        switch (prop.type) {
            case ScenePropDef::Type::RectPatch:
                fillRect(r, prop.rect, prop.color.r, prop.color.g, prop.color.b, prop.color.a);
                break;

            case ScenePropDef::Type::SparkleRing:
                SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_ADD);
                for (int k = 0; k < prop.count; ++k) {
                    float a = time_ * prop.speed + k * (6.283185f / std::max(1, prop.count));
                    int sx = static_cast<int>(prop.centerX + std::cos(a) * prop.radiusX);
                    int sy = static_cast<int>(prop.centerY + std::sin(a) * prop.radiusY);
                    fillRect(r, {sx, sy, 2, 2}, prop.color.r, prop.color.g, prop.color.b, prop.color.a);
                }
                SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
                break;

            case ScenePropDef::Type::ItemIcon:
                if (const ItemDef* it = findItem(prop.itemId)) {
                    if (const VImage* img = getTexture(it->iconFile); img && img->texture) {
                        SDL_Rect dst{prop.rect.x, prop.rect.y, prop.rect.w, prop.rect.h};
                        SDL_RenderCopy(r, img->texture, nullptr, &dst);
                    }
                }
                break;

            case ScenePropDef::Type::Sprite:
                if (const VImage* img = getTexture(prop.imageFile); img && img->texture) {
                    SDL_Rect dst{prop.rect.x, prop.rect.y, prop.rect.w, prop.rect.h};
                    SDL_RenderCopy(r, img->texture, nullptr, &dst);
                }
                break;
        }
    }

    struct ActorDraw {
        const VImage* img;
        int frameIdx;
        int frameW;
        int frameH;
        int displayW;
        int displayH;
        float footX;
        float footY;
        float scale;
        bool flipH;
        bool drawShadow;
    };
    std::vector<ActorDraw> drawList;

    // 2. Scene NPCs
    for (const auto& place : scene.actors) {
        if (!evalConditions(place.when)) continue;
        const ActorDef* def = findActor(place.actorId);
        if (!def) continue;
        const VImage* img = getTexture(def->spriteFile);
        if (!img || !img->texture) continue;

        bool talking = !speechQueue_.empty() && speechQueue_.front().portraitActorId == def->id;
        int frame = def->idleFrame;
        float ax = place.x;
        float ay = place.y;

        if (mode_ == ScreenMode::Duel && place.isDuelOpponent) {
            frame = (duelClashTimer_ > 0.0f)
                ? (duelClashDir_ > 0 ? def->duelHitFrame : def->duelAttackFrame)
                : def->duelAttackFrame;
            ax = place.duelBaseX + duelScore_ * 5.0f + (duelClashTimer_ > 0.0f ? duelClashDir_ * 6.0f : 0.0f);
            ay = place.duelY;
        } else if (talking && def->talkFrame != def->idleFrame) {
            frame = (static_cast<int>(time_ * 5.0f) % 2 == 0) ? def->talkFrame : def->idleFrame;
        } else if (def->idleAltFrame != def->idleFrame && def->idleCyclePeriod > 0.01f) {
            frame = (std::fmod(time_, def->idleCyclePeriod) > def->idleAltThreshold) ? def->idleAltFrame : def->idleFrame;
        }

        float scale = (place.scaleOverride > 0.0f) ? place.scaleOverride : roomScaleAt(scene, ay);
        drawList.push_back({img, frame, def->frameW, def->frameH, def->displayW, def->displayH, ax, ay, scale, place.flipH, place.drawShadow});
    }

    // 3. Player actor
    float pX = playerX_;
    float pY = playerY_;
    if (const ActorDef* pDef = findActor(pack_.playerActorId)) {
        const VImage* pImg = getTexture(pDef->spriteFile);
        if (pImg && pImg->texture) {
            float pScale = roomScaleAt(scene, pY);
            int pFrame = pDef->idleFrame;
            bool pTalking = !speechQueue_.empty() && speechQueue_.front().portraitActorId == pDef->id;

            if (mode_ == ScreenMode::Duel) {
                pFrame = pDef->duelFrame;
                pX = pack_.duel.playerX + duelScore_ * 5.0f + (duelClashTimer_ > 0.0f ? duelClashDir_ * 7.0f : 0.0f);
                pY = pack_.duel.playerY;
                pScale = roomScaleAt(scene, pY);
            } else if (walking_ && !pDef->walkFrames.empty()) {
                pFrame = pDef->walkFrames[static_cast<size_t>(walkAnim_) % pDef->walkFrames.size()];
            } else if (pTalking) {
                pFrame = (static_cast<int>(time_ * 5.0f) % 2 == 0) ? pDef->talkFrame : pDef->idleFrame;
            } else if (pDef->idleAltFrame != pDef->idleFrame && pDef->idleCyclePeriod > 0.01f) {
                pFrame = (std::fmod(time_, pDef->idleCyclePeriod) > pDef->idleAltThreshold) ? pDef->idleAltFrame : pDef->idleFrame;
            }
            drawList.push_back({pImg, pFrame, pDef->frameW, pDef->frameH, pDef->displayW, pDef->displayH, pX, pY, pScale, facingLeft_, true});
        }
    }

    // 4. Y-sorted back-to-front draw
    std::stable_sort(drawList.begin(), drawList.end(), [](const ActorDraw& a, const ActorDraw& b) {
        return a.footY < b.footY;
    });

    for (const auto& act : drawList) {
        int dw = static_cast<int>(act.displayW * act.scale);
        int dh = static_cast<int>(act.displayH * act.scale);
        if (act.drawShadow) {
            if (glowTex_) {
                // Two-layer soft elliptical contact shadow (ambient penumbra + crisp dark shoe contact!)
                SDL_SetTextureBlendMode(glowTex_, SDL_BLENDMODE_BLEND);
                SDL_SetTextureColorMod(glowTex_, 4, 3, 10);
                int sw = static_cast<int>(dw * 0.96f);
                int sh = std::max(8, static_cast<int>(dw * 0.25f));
                SDL_SetTextureAlphaMod(glowTex_, 165);
                SDL_Rect shDst{static_cast<int>(act.footX) - sw / 2, static_cast<int>(act.footY) - sh / 2 - 1, sw, sh};
                SDL_RenderCopy(r, glowTex_, nullptr, &shDst);
                int cw = static_cast<int>(dw * 0.62f);
                int ch = std::max(5, static_cast<int>(dw * 0.14f));
                SDL_SetTextureAlphaMod(glowTex_, 215);
                SDL_Rect cDst{static_cast<int>(act.footX) - cw / 2, static_cast<int>(act.footY) - ch / 2 - 1, cw, ch};
                SDL_RenderCopy(r, glowTex_, nullptr, &cDst);
                SDL_SetTextureBlendMode(glowTex_, SDL_BLENDMODE_ADD);
            } else {
                fillRect(r, {static_cast<int>(act.footX) - dw / 3, static_cast<int>(act.footY) - 2, (dw * 2) / 3, 4},
                         8, 4, 16, 115);
            }
        }
        SDL_Rect src{act.frameIdx * act.frameW, 0, act.frameW, act.frameH};
        SDL_Rect dst{static_cast<int>(act.footX) - dw / 2, static_cast<int>(act.footY) - dh, dw, dh};
        SDL_RenderCopyEx(r, act.img->texture, &src, &dst, 0.0, nullptr,
                         act.flipH ? SDL_FLIP_HORIZONTAL : SDL_FLIP_NONE);
    }

    // 5. Duel rapiers & clash sparks
    if (mode_ == ScreenMode::Duel && pack_.duel.enabled) {
        float oppX = pack_.duel.opponentX + duelScore_ * 5.0f + (duelClashTimer_ > 0.0f ? duelClashDir_ * 6.0f : 0.0f);
        float dY = pack_.duel.playerY;
        float dScale = roomScaleAt(scene, dY);
        int jHandX = static_cast<int>(pX + 9.0f * dScale);
        int jHandY = static_cast<int>(dY - 24.0f * dScale);
        int lHandX = static_cast<int>(oppX - 12.0f * dScale);
        int lHandY = static_cast<int>(dY - 26.0f * dScale);

        int midX = (jHandX + lHandX) / 2;
        int midY = (jHandY + lHandY) / 2 - 4 + static_cast<int>(std::sin(time_ * 12.0f) * 2.5f);
        bool oppRecoiling = (duelClashTimer_ > 0.0f && duelClashDir_ > 0);

        if (pack_.duel.showSwords) {
            SDL_SetRenderDrawColor(r, 232, 245, 255, 255);
            int jTipX = oppRecoiling ? (midX + 10) : (midX + 4);
            int jTipY = oppRecoiling ? (midY - 6) : (midY - 3);
            SDL_RenderDrawLine(r, jHandX, jHandY, jTipX, jTipY);
            SDL_RenderDrawLine(r, jHandX, jHandY + 1, jTipX, jTipY + 1);

            SDL_SetRenderDrawColor(r, 255, 224, 146, 255);
            if (oppRecoiling) {
                int rHandX = static_cast<int>(oppX - 7.0f * dScale);
                int rHandY = static_cast<int>(dY - 30.0f * dScale);
                SDL_RenderDrawLine(r, rHandX, rHandY, rHandX - 12, rHandY - 14);
                SDL_RenderDrawLine(r, rHandX, rHandY + 1, rHandX - 12, rHandY - 13);
            } else {
                SDL_RenderDrawLine(r, lHandX, lHandY, midX - 4, midY + 2);
                SDL_RenderDrawLine(r, lHandX, lHandY + 1, midX - 4, midY + 3);
            }
        }

        if (duelClashTimer_ > 0.0f) {
            SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_ADD);
            for (int k = 0; k < 10; ++k) {
                float ang = k * 0.628f + time_ * 8.0f;
                float dist = (0.70f - duelClashTimer_) * 34.0f;
                int sx = midX + static_cast<int>(std::cos(ang) * dist);
                int sy = midY + static_cast<int>(std::sin(ang) * dist);
                fillRect(r, {sx, sy, 2, 2}, 255, 238, 142, 220);
            }
            SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
        }
    }
}

void Game::renderLightingAndParticles(SDL_Renderer* r, const SceneDef& scene) {
    if (glowTex_) {
        for (const auto& l : scene.lights) {
            float flick = 1.0f + std::sin(time_ * 5.3f + l.phase) * l.flickerAmp
                               + std::sin(time_ * 13.7f + l.phase * 2.1f) * (l.flickerAmp * 0.4f);
            int rad = static_cast<int>(l.radius * flick);
            SDL_SetTextureColorMod(glowTex_, l.r, l.g, l.b);
            SDL_SetTextureAlphaMod(glowTex_, 92);
            SDL_Rect dst{static_cast<int>(l.x) - rad, static_cast<int>(l.y) - rad, rad * 2, rad * 2};
            SDL_RenderCopy(r, glowTex_, nullptr, &dst);
        }
    }

    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_ADD);
    for (const auto& p : particles_) {
        float lifeT = p.life / p.maxLife;
        float fade = std::sin(lifeT * 3.14159f);
        uint8_t a = static_cast<uint8_t>(std::clamp(fade, 0.0f, 1.0f) * 175.0f);
        fillRect(r, {static_cast<int>(p.x), static_cast<int>(p.y), p.size, p.size},
                 p.r, p.g, p.b, a);
    }
    SDL_SetRenderDrawBlendMode(r, SDL_BLENDMODE_BLEND);
}

void Game::renderPortrait(SDL_Renderer* r, const std::string& actorId, bool rightSide) {
    const ActorDef* def = findActor(actorId);
    if (!def || def->portraitFile.empty()) return;
    const VImage* img = getTexture(def->portraitFile);

    int px = rightSide ? (VIRTUAL_W - 64) : 8;
    int py = 8;
    drawBevelBox(r, {px - 3, py - 3, 62, 70}, Color{20, 10, 34, 232}, def->borderColor, Color{58, 28, 72, 255});
    if (img && img->texture) {
        SDL_Rect dst{px, py, 56, 56};
        SDL_RenderCopy(r, img->texture, nullptr, &dst);
    }
    PixelFont::drawShadowed(r, px + 28, py + 58, def->name, def->borderColor, 1, true);
}

void Game::renderScummPanel(SDL_Renderer* r) {
    fillRect(r, {0, SENTENCE_Y, VIRTUAL_W, SENTENCE_H}, 18, 9, 34);
    SDL_SetRenderDrawColor(r, 178, 128, 56, 255);
    SDL_RenderDrawLine(r, 0, SENTENCE_Y, VIRTUAL_W, SENTENCE_Y);
    SDL_SetRenderDrawColor(r, 92, 48, 108, 255);
    SDL_RenderDrawLine(r, 0, SENTENCE_Y + SENTENCE_H - 1, VIRTUAL_W, SENTENCE_Y + SENTENCE_H - 1);

    std::string sent = buildSentence();
    Color sentCol = !selectedItem_.empty() ? COL_ROSE : COL_GOLD;
    PixelFont::drawShadowed(r, VIRTUAL_W / 2, SENTENCE_Y + 3, sent, sentCol, 1, true);

    fillRect(r, {0, PANEL_Y, VIRTUAL_W, PANEL_H}, 13, 7, 25);

    int hv = hoveredVerbIndex();
    for (int i = 0; i < 9; ++i) {
        Rect rc = verbButtonRect(i);
        bool isActive = (activeVerb_ == VERB_GRID[i]);
        bool isHover = (hv == i);

        Color bg = isActive ? Color{96, 28, 66, 255}
                 : isHover  ? Color{54, 24, 72, 255}
                            : Color{28, 16, 48, 255};
        Color hi = isActive ? COL_ROSE : (isHover ? COL_GOLD : Color{92, 58, 122, 255});
        Color lo = Color{10, 5, 18, 255};
        drawBevelBox(r, rc, bg, hi, lo);

        Color txt = isActive ? COL_WHITE : (isHover ? COL_GOLD : Color{216, 198, 232, 255});
        PixelFont::drawShadowed(r, rc.x + rc.w / 2, rc.y + 4, verbLabel(VERB_GRID[i]), txt, 1, true);
    }

    drawBevelBox(r, {172, PANEL_Y + 2, 36, 29}, Color{24, 12, 42, 255},
                 Color{154, 112, 58, 255}, Color{10, 5, 18, 255});
    PixelFont::drawShadowed(r, 190, PANEL_Y + 6, pack_.ui.progressLabel, COL_DIM, 1, true);
    char buf[16];
    std::snprintf(buf, sizeof(buf), "%d / %d", completedProgress(), std::max(1, pack_.ui.progressTotal));
    PixelFont::drawShadowed(r, 190, PANEL_Y + 18, buf, COL_GOLD, 1, true);

    Rect hrc = hintButtonRect();
    bool hHover = hrc.contains(static_cast<int>(cursorX_), static_cast<int>(cursorY_));
    drawBevelBox(r, hrc,
                 hHover ? Color{86, 32, 72, 255} : Color{36, 18, 56, 255},
                 hHover ? COL_GOLD : Color{138, 82, 134, 255},
                 Color{10, 5, 18, 255});
    PixelFont::drawShadowed(r, hrc.x + hrc.w / 2, hrc.y + 4, pack_.ui.hintButtonLabel,
                            hHover ? COL_GOLD : COL_SCARLETT, 1, true);

    int hInv = hoveredInventoryIndex();
    for (int i = 0; i < 10; ++i) {
        Rect rc = invSlotRect(i);
        int realIdx = invScroll_ + i;
        bool occupied = (realIdx < static_cast<int>(inventory_.size()));
        bool isSel = occupied && (inventory_[realIdx] == selectedItem_);
        bool isHov = (realIdx == hInv);

        Color bg = isSel ? Color{96, 28, 66, 255}
                 : isHov ? Color{50, 24, 70, 255}
                         : Color{22, 12, 38, 255};
        Color hi = isSel ? COL_ROSE : (isHov ? COL_GOLD : Color{72, 46, 102, 255});
        drawBevelBox(r, rc, bg, hi, Color{9, 5, 16, 255});

        if (occupied) {
            const ItemDef* def = findItem(inventory_[realIdx]);
            const VImage* ic = def ? getTexture(def->iconFile) : nullptr;
            if (ic && ic->texture) {
                SDL_Rect dst{rc.x + (rc.w - 16) / 2, rc.y + (rc.h - 16) / 2, 16, 16};
                SDL_RenderCopy(r, ic->texture, nullptr, &dst);
            } else {
                PixelFont::drawShadowed(r, rc.x + rc.w / 2, rc.y + 8, "?", COL_GOLD, 1, true);
            }
        }
    }
}

void Game::renderDialoguePanel(SDL_Renderer* r) {
    fillRect(r, {0, SENTENCE_Y, VIRTUAL_W, SENTENCE_H}, 22, 10, 40);
    SDL_SetRenderDrawColor(r, 212, 152, 72, 255);
    SDL_RenderDrawLine(r, 0, SENTENCE_Y, VIRTUAL_W, SENTENCE_Y);
    PixelFont::drawShadowed(r, VIRTUAL_W / 2, SENTENCE_Y + 3, buildSentence(), COL_GOLD, 1, true);

    fillRect(r, {0, PANEL_Y, VIRTUAL_W, PANEL_H}, 14, 7, 28);

    std::vector<std::string> list;
    if (mode_ == ScreenMode::Duel) {
        list = duelOptions_;
    } else {
        for (const auto& c : activeChoices_) list.push_back(c.label);
    }

    if (mode_ == ScreenMode::Duel && !duelAwaitingChoice_) {
        PixelFont::drawShadowed(r, VIRTUAL_W / 2, PANEL_Y + 22, pack_.ui.duelContinuePrompt, COL_DIM, 1, true);
        return;
    }

    for (size_t i = 0; i < list.size() && i < 4; ++i) {
        Rect rc = dialogueChoiceRect(static_cast<int>(i));
        bool sel = (static_cast<int>(i) == selectedChoice_);
        if (sel) {
            fillRect(r, rc, 78, 24, 62, 225);
            drawRect(r, rc, 238, 174, 82, 210);
        }
        std::string line = (sel ? "> " : "  ") + list[i];
        PixelFont::drawShadowed(r, rc.x + 4, rc.y + 2, line, sel ? COL_GOLD : COL_WHITE, 1, false);
    }
}

void Game::renderDuelOverlay(SDL_Renderer* r) {
    Rect bar{108, 8, 210, 18};
    drawBevelBox(r, bar, Color{18, 8, 32, 220}, COL_GOLD, Color{54, 22, 62, 255});
    PixelFont::drawShadowed(r, bar.x + bar.w / 2, bar.y + 2, pack_.ui.duelHeader, COL_SCARLETT, 1, true);

    int meterX = bar.x + 12;
    int meterY = bar.y + 11;
    int meterW = bar.w - 24;
    fillRect(r, {meterX, meterY, meterW, 4}, 38, 22, 58);

    float span = static_cast<float>(std::max(1, pack_.duel.winScore - pack_.duel.loseScore));
    float norm = std::clamp((duelScore_ - pack_.duel.loseScore) / span, 0.0f, 1.0f);
    int split = meterX + static_cast<int>(norm * meterW);
    fillRect(r, {meterX, meterY, split - meterX, 4}, 236, 78, 128);
    fillRect(r, {split, meterY, meterX + meterW - split, 4}, 242, 192, 82);
    fillRect(r, {split - 2, meterY - 1, 4, 6}, 255, 250, 238);
}

void Game::renderToast(SDL_Renderer* r) {
    float alpha = std::clamp(toastTimer_ * 1.4f, 0.0f, 1.0f);
    uint8_t bgA = static_cast<uint8_t>(alpha * 215.0f);
    uint8_t brA = static_cast<uint8_t>(alpha * 245.0f);
    int w = std::max(116, static_cast<int>(toastText_.size()) * 6 + 20);
    Rect box{8, 8, std::min(w, VIRTUAL_W - 16), 18};
    fillRect(r, box, 18, 10, 36, bgA);
    drawRect(r, box, 108, 255, 206, brA);
    PixelFont::drawShadowed(r, box.x + box.w / 2, box.y + 5, toastText_, COL_PARROT, 1, true);
}

void Game::renderPauseOverlay(SDL_Renderer* r) {
    fillRect(r, {0, 0, VIRTUAL_W, VIRTUAL_H}, 8, 4, 16, 175);
    Rect box{54, 22, VIRTUAL_W - 108, 180};
    drawBevelBox(r, box, Color{24, 12, 44, 245}, COL_GOLD, Color{92, 42, 98, 255});

    PixelFont::drawOutlined(r, VIRTUAL_W / 2, 30, pack_.ui.pauseTitle, COL_GOLD, 1, true);
    PixelFont::drawShadowed(r, VIRTUAL_W / 2, 46, pack_.ui.pauseSwitchHeader, COL_SCARLETT, 1, true);
    for (size_t i = 0; i < pack_.ui.pauseSwitchLines.size() && i < 4; ++i) {
        PixelFont::drawShadowed(r, VIRTUAL_W / 2, 57 + static_cast<int>(i) * 10,
                                pack_.ui.pauseSwitchLines[i], COL_WHITE, 1, true);
    }

    PixelFont::drawShadowed(r, VIRTUAL_W / 2, 104, pack_.ui.pauseDesktopHeader, COL_SCARLETT, 1, true);
    for (size_t i = 0; i < pack_.ui.pauseDesktopLines.size() && i < 2; ++i) {
        PixelFont::drawShadowed(r, VIRTUAL_W / 2, 115 + static_cast<int>(i) * 10,
                                pack_.ui.pauseDesktopLines[i], COL_WHITE, 1, true);
    }

    int cx = static_cast<int>(cursorX_);
    int cy = static_cast<int>(cursorY_);
    Rect sav = pauseSaveRect();
    Rect lod = pauseLoadRect();
    Rect res = pauseResumeRect();
    Rect qut = pauseQuitRect();
    bool savHov = sav.contains(cx, cy);
    bool lodHov = lod.contains(cx, cy) && hasSave_;
    bool resHov = res.contains(cx, cy);
    bool qutHov = qut.contains(cx, cy);

    drawBevelBox(r, sav, savHov ? Color{34, 86, 72, 255} : Color{24, 42, 52, 255},
                 savHov ? COL_GOLD : COL_PARROT, Color{10, 5, 18, 255});
    drawBevelBox(r, lod, lodHov ? Color{44, 68, 96, 255} : Color{26, 20, 46, 255},
                 lodHov ? COL_GOLD : (hasSave_ ? COL_NARRATOR : Color{72, 58, 86, 255}), Color{10, 5, 18, 255});
    drawBevelBox(r, res, resHov ? Color{86, 32, 72, 255} : Color{36, 18, 56, 255},
                 resHov ? COL_GOLD : COL_SCARLETT, Color{10, 5, 18, 255});
    drawBevelBox(r, qut, qutHov ? Color{98, 26, 48, 255} : Color{36, 18, 56, 255},
                 qutHov ? COL_GOLD : Color{168, 72, 96, 255}, Color{10, 5, 18, 255});

    PixelFont::drawShadowed(r, sav.x + sav.w / 2, sav.y + 5, pack_.ui.pauseSave, savHov ? COL_GOLD : COL_PARROT, 1, true);
    PixelFont::drawShadowed(r, lod.x + lod.w / 2, lod.y + 5, pack_.ui.pauseLoad,
                            hasSave_ ? (lodHov ? COL_GOLD : COL_WHITE) : Color{110, 96, 126, 255}, 1, true);
    PixelFont::drawShadowed(r, res.x + res.w / 2, res.y + 5, pack_.ui.pauseResume, resHov ? COL_GOLD : COL_WHITE, 1, true);
    PixelFont::drawShadowed(r, qut.x + qut.w / 2, qut.y + 5, pack_.ui.pauseQuit, qutHov ? COL_GOLD : COL_SCARLETT, 1, true);
}

void Game::renderEnding(SDL_Renderer* r) {
    const auto& es = pack_.endingScreen;
    const VImage* bg = getTexture(es.backgroundFile.empty() ? pack_.titleScreen.backgroundFile : es.backgroundFile);
    if (bg && bg->texture) {
        SDL_Rect dst{0, 0, VIRTUAL_W, VIRTUAL_H};
        SDL_RenderCopy(r, bg->texture, nullptr, &dst);
    } else {
        fillRect(r, {0, 0, VIRTUAL_W, VIRTUAL_H}, 18, 10, 38);
    }

    fillRect(r, {36, 20, VIRTUAL_W - 72, 194}, 16, 7, 30, 192);
    drawRect(r, {38, 22, VIRTUAL_W - 76, 190}, 238, 182, 86, 230);

    if (const ActorDef* la = findActor(es.leftPortraitActor)) {
        if (const VImage* img = getTexture(la->portraitFile); img && img->texture) {
            drawBevelBox(r, {96, 32, 60, 60}, Color{20, 10, 34, 255}, la->borderColor, Color{72, 34, 82, 255});
            SDL_Rect d{98, 34, 56, 56};
            SDL_RenderCopy(r, img->texture, nullptr, &d);
        }
    }
    if (const ActorDef* ra = findActor(es.rightPortraitActor)) {
        if (const VImage* img = getTexture(ra->portraitFile); img && img->texture) {
            drawBevelBox(r, {VIRTUAL_W - 156, 32, 60, 60}, Color{20, 10, 34, 255}, ra->borderColor, Color{72, 34, 82, 255});
            SDL_Rect d{VIRTUAL_W - 154, 34, 56, 56};
            SDL_RenderCopy(r, img->texture, nullptr, &d);
        }
    }

    if (!es.centerSymbol.empty()) {
        PixelFont::drawOutlined(r, VIRTUAL_W / 2, 54, es.centerSymbol, COL_ROSE, 2, true);
    }
    PixelFont::drawOutlined(r, VIRTUAL_W / 2, 98, es.title, COL_GOLD, 2, true);
    PixelFont::drawSpeechBlock(r, VIRTUAL_W / 2, 180, es.body, COL_WHITE, 324);

    float pulse = 0.55f + 0.45f * std::sin(time_ * 4.0f);
    Color pcol{255, static_cast<uint8_t>(195 + 60 * pulse), 132, 255};
    PixelFont::drawOutlined(r, VIRTUAL_W / 2, 198, es.prompt, pcol, 1, true);
}

void Game::renderCursor(SDL_Renderer* r) {
    int cx = static_cast<int>(cursorX_);
    int cy = static_cast<int>(cursorY_);
    bool hot = false;
    bool isExitHover = false;

    if (mode_ == ScreenMode::Playing) {
        const HotspotDef* hs = hoveredHotspot();
        if (hs) {
            hot = true;
            isExitHover = hs->isExit;
        } else if (hoveredVerbIndex() >= 0 || hoveredInventoryIndex() >= 0 ||
                   hintButtonRect().contains(cx, cy)) {
            hot = true;
        }
    } else if (mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel) {
        hot = (hoveredDialogueChoice() >= 0);
    } else if (mode_ == ScreenMode::Title && hasSave_) {
        hot = titleContinueRect().contains(cx, cy) || titleNewGameRect().contains(cx, cy);
    } else if (mode_ == ScreenMode::Pause) {
        hot = pauseSaveRect().contains(cx, cy) || (hasSave_ && pauseLoadRect().contains(cx, cy)) ||
              pauseResumeRect().contains(cx, cy) || pauseQuitRect().contains(cx, cy);
    }

    Color col = isExitHover ? COL_PARROT : (hot ? COL_ROSE : COL_GOLD);
    if (hot && (static_cast<int>(time_ * 8.0f) % 2 == 0)) col = COL_WHITE;

    SDL_SetRenderDrawColor(r, 10, 5, 18, 220);
    SDL_RenderDrawLine(r, cx - 6, cy + 1, cx - 2, cy + 1);
    SDL_RenderDrawLine(r, cx + 2, cy + 1, cx + 6, cy + 1);
    SDL_RenderDrawLine(r, cx + 1, cy - 6, cx + 1, cy - 2);
    SDL_RenderDrawLine(r, cx + 1, cy + 2, cx + 1, cy + 6);

    SDL_SetRenderDrawColor(r, col.r, col.g, col.b, 255);
    SDL_RenderDrawLine(r, cx - 6, cy, cx - 2, cy);
    SDL_RenderDrawLine(r, cx + 2, cy, cx + 6, cy);
    SDL_RenderDrawLine(r, cx, cy - 6, cx, cy - 2);
    SDL_RenderDrawLine(r, cx, cy + 2, cx, cy + 6);
    SDL_RenderDrawPoint(r, cx, cy);
}

void Game::renderCRT(SDL_Renderer* r) {
    SDL_SetRenderDrawColor(r, 6, 2, 14, 28);
    for (int y = 0; y < VIRTUAL_H; y += 2) {
        SDL_RenderDrawLine(r, 0, y, VIRTUAL_W, y);
    }
    drawRect(r, {0, 0, VIRTUAL_W, VIRTUAL_H}, 14, 6, 24, 95);
    drawRect(r, {1, 1, VIRTUAL_W - 2, VIRTUAL_H - 2}, 14, 6, 24, 55);
}

} // namespace vc
