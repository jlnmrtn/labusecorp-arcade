#include "game.hpp"
#include "json.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <sys/stat.h>

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
EM_JS(void, vcWebPersistSave, (const char* gameId, const char* jsonData), {
    try {
        var id = UTF8ToString(gameId);
        var data = UTF8ToString(jsonData);
        if (typeof localStorage !== 'undefined') {
            localStorage.setItem('vc_save_' + id, data);
        }
        if (typeof window !== 'undefined' && typeof window.vcOnSaveUpdated === 'function') {
            window.vcOnSaveUpdated(id, true);
        }
    } catch (e) {
        console.warn('[velvet] Failed to persist save to localStorage:', e);
    }
});
#endif

namespace vc {

// ============================================================================
// 2D POLYGONAL WALKBOX & TILE COLLISION GEOMETRY
// ============================================================================
static bool pointInPolygon(float x, float y, const std::vector<Point>& poly) {
    if (poly.size() < 3) return true;
    bool inside = false;
    size_t n = poly.size();
    for (size_t i = 0, j = n - 1; i < n; j = i++) {
        float xi = poly[i].x, yi = poly[i].y;
        float xj = poly[j].x, yj = poly[j].y;
        bool intersect = ((yi > y) != (yj > y)) &&
                         (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-6f) + xi);
        if (intersect) inside = !inside;
    }
    return inside;
}

static Point closestPointOnSegment(Point p, Point a, Point b) {
    float abx = b.x - a.x;
    float aby = b.y - a.y;
    float len2 = abx * abx + aby * aby;
    if (len2 < 1e-6f) return a;
    float t = std::clamp(((p.x - a.x) * abx + (p.y - a.y) * aby) / len2, 0.0f, 1.0f);
    return Point{a.x + abx * t, a.y + aby * t};
}

static float distSq(Point a, Point b) {
    float dx = a.x - b.x;
    float dy = a.y - b.y;
    return dx * dx + dy * dy;
}

static const char* modeToString(ScreenMode m) {
    switch (m) {
        case ScreenMode::Title:    return "title";
        case ScreenMode::Playing:  return "playing";
        case ScreenMode::Dialogue: return "dialogue";
        case ScreenMode::Duel:     return "duel";
        case ScreenMode::Pause:    return "pause";
        case ScreenMode::Ending:   return "ending";
    }
    return "playing";
}

bool Game::isTileBlocked(const SceneDef& scene, float x, float y) const {
    for (const auto& layer : scene.tileLayers) {
        if (layer.width <= 0 || layer.height <= 0 || layer.data.empty()) continue;
        auto tsIt = pack_.tilesets.find(layer.tilesetId);
        if (tsIt == pack_.tilesets.end()) continue;
        const TilesetDef& ts = tsIt->second;
        if (ts.tileW <= 0 || ts.tileH <= 0) continue;

        int lx = static_cast<int>(std::floor(x)) - layer.offsetX;
        int ly = static_cast<int>(std::floor(y)) - layer.offsetY;
        if (lx < 0 || ly < 0) continue;
        int tx = lx / ts.tileW;
        int ty = ly / ts.tileH;
        if (tx < 0 || tx >= layer.width || ty < 0 || ty >= layer.height) continue;

        size_t idx = static_cast<size_t>(ty * layer.width + tx);
        if (idx >= layer.data.size()) continue;
        int gid = layer.data[idx];
        if (gid <= 0) continue;

        if (layer.collision) return true;
        auto metaIt = ts.tiles.find(gid);
        if (metaIt != ts.tiles.end() && metaIt->second.solid) return true;
    }
    return false;
}

bool Game::isPointWalkable(const SceneDef& scene, float x, float y) const {
    if (scene.walkPoly.size() >= 3) {
        if (!pointInPolygon(x, y, scene.walkPoly)) return false;
    } else {
        if (x < scene.walkMinX || x > scene.walkMaxX || y < scene.walkMinY || y > scene.walkMaxY) {
            return false;
        }
    }

    for (const auto& obs : scene.obstacles) {
        if (!evalConditions(obs.when)) continue;
        if (x > obs.box.x && x < obs.box.x + obs.box.w &&
            y > obs.box.y && y < obs.box.y + obs.box.h) {
            return false;
        }
    }

    if (isTileBlocked(scene, x, y)) return false;
    return true;
}

Point Game::clampToWalkable(const SceneDef& scene, float x, float y) const {
    Point p{x, y};
    if (isPointWalkable(scene, x, y)) return p;

    // Check active dynamic obstacle boxes first
    bool insideBase = (scene.walkPoly.size() >= 3)
        ? pointInPolygon(x, y, scene.walkPoly)
        : (x >= scene.walkMinX && x <= scene.walkMaxX && y >= scene.walkMinY && y <= scene.walkMaxY);

    if (insideBase) {
        for (const auto& obs : scene.obstacles) {
            if (!evalConditions(obs.when)) continue;
            if (x > obs.box.x && x < obs.box.x + obs.box.w &&
                y > obs.box.y && y < obs.box.y + obs.box.h) {
                float leftX  = static_cast<float>(obs.box.x) - 2.0f;
                float rightX = static_cast<float>(obs.box.x + obs.box.w) + 2.0f;
                float downY  = static_cast<float>(obs.box.y + obs.box.h) + 2.0f;
                float dLeft  = std::fabs(x - leftX);
                float dRight = std::fabs(x - rightX);
                float dDown  = std::fabs(y - downY);
                Point cand = (dDown <= dLeft && dDown <= dRight)
                    ? Point{x, downY}
                    : ((dLeft < dRight) ? Point{leftX, y} : Point{rightX, y});
                if (isPointWalkable(scene, cand.x, cand.y)) return cand;
            }
        }
    }

    // Clamp to walkPoly or walkBounds
    Point best = p;
    if (scene.walkPoly.size() >= 3 && !insideBase) {
        best = scene.walkPoly[0];
        float bestD2 = 1e18f;
        size_t n = scene.walkPoly.size();
        Point centroid{0.0f, 0.0f};
        for (const auto& v : scene.walkPoly) { centroid.x += v.x; centroid.y += v.y; }
        centroid.x /= static_cast<float>(n);
        centroid.y /= static_cast<float>(n);

        for (size_t i = 0; i < n; ++i) {
            Point cand = closestPointOnSegment(p, scene.walkPoly[i], scene.walkPoly[(i + 1) % n]);
            float d2 = distSq(p, cand);
            if (d2 < bestD2) {
                bestD2 = d2;
                best = cand;
            }
        }
        float dx = centroid.x - best.x;
        float dy = centroid.y - best.y;
        float len = std::sqrt(dx * dx + dy * dy);
        if (len > 1e-4f) {
            Point nudged{best.x + (dx / len) * 1.5f, best.y + (dy / len) * 1.5f};
            if (isPointWalkable(scene, nudged.x, nudged.y)) return nudged;
        }
    } else {
        best.x = std::clamp(x, static_cast<float>(scene.walkMinX), static_cast<float>(scene.walkMaxX));
        best.y = std::clamp(y, static_cast<float>(scene.walkMinY), static_cast<float>(scene.walkMaxY));
    }

    if (isPointWalkable(scene, best.x, best.y)) return best;

    // Fallback ring search (for tilemap solid tiles or nested obstacles)
    for (float rad = 4.0f; rad <= 72.0f; rad += 4.0f) {
        for (int k = 0; k < 16; ++k) {
            float ang = k * (6.283185f / 16.0f);
            float cx = best.x + std::cos(ang) * rad;
            float cy = best.y + std::sin(ang) * rad;
            if (isPointWalkable(scene, cx, cy)) return Point{cx, cy};
        }
    }

    return best;
}

bool Game::isSegmentWalkable(const SceneDef& scene, Point a, Point b) const {
    constexpr int SAMPLES = 18;
    for (int i = 1; i < SAMPLES; ++i) {
        float t = static_cast<float>(i) / static_cast<float>(SAMPLES);
        float px = a.x + (b.x - a.x) * t;
        float py = a.y + (b.y - a.y) * t;
        if (!isPointWalkable(scene, px, py)) return false;
    }
    return true;
}

float Game::roomScaleAt(const SceneDef& scene, float y) const {
    float span = std::max(1.0f, static_cast<float>(scene.walkMaxY - scene.walkMinY));
    float t = std::clamp((y - scene.walkMinY) / span, 0.0f, 1.0f);
    return scene.scaleTop + t * (scene.scaleBottom - scene.scaleTop);
}

// ============================================================================
// LOOKUPS, STATE & CONDITION / ACTION ENGINE
// ============================================================================
const SceneDef* Game::currentScene() const {
    auto it = pack_.scenes.find(currentSceneId_);
    return (it != pack_.scenes.end()) ? &it->second : nullptr;
}

const ActorDef* Game::findActor(const std::string& actorId) const {
    auto it = pack_.actors.find(actorId);
    return (it != pack_.actors.end()) ? &it->second : nullptr;
}

const ItemDef* Game::findItem(const std::string& itemId) const {
    auto it = pack_.items.find(itemId);
    return (it != pack_.items.end()) ? &it->second : nullptr;
}

const HotspotDef* Game::findHotspot(const SceneDef& scene, const std::string& id) const {
    for (const auto& h : scene.hotspots) {
        if (h.id == id) return &h;
    }
    return nullptr;
}

bool Game::isHotspotVisible(const HotspotDef& hs) const {
    return evalConditions(hs.visibleWhen);
}

bool Game::getFlag(const std::string& name) const {
    auto it = flags_.find(name);
    return (it != flags_.end()) ? it->second : false;
}

void Game::setFlag(const std::string& name, bool value) {
    if (name.empty()) return;
    bool prev = getFlag(name);
    flags_[name] = value;
    if (autosaveEnabled_ && prev != value &&
        (mode_ == ScreenMode::Playing || mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel)) {
        saveGame(true);
    }
}

int Game::getCounter(const std::string& name) const {
    auto it = counters_.find(name);
    return (it != counters_.end()) ? it->second : 0;
}

void Game::incCounter(const std::string& name) {
    if (!name.empty()) counters_[name] = getCounter(name) + 1;
}

int Game::completedProgress() const {
    int n = 0;
    for (const auto& f : pack_.ui.progressFlags) {
        if (getFlag(f)) ++n;
    }
    return n;
}

bool Game::hasItem(const std::string& id) const {
    if (id.empty()) return false;
    return std::find(inventory_.begin(), inventory_.end(), id) != inventory_.end();
}

void Game::addItem(const std::string& id) {
    if (id.empty() || hasItem(id)) return;
    inventory_.push_back(id);
    audio_.playSfx(SfxId::Pickup);
    if (autosaveEnabled_ &&
        (mode_ == ScreenMode::Playing || mode_ == ScreenMode::Dialogue || mode_ == ScreenMode::Duel)) {
        saveGame(true);
    }
}

void Game::removeItem(const std::string& id) {
    auto it = std::find(inventory_.begin(), inventory_.end(), id);
    if (it != inventory_.end()) inventory_.erase(it);
    if (selectedItem_ == id) selectedItem_.clear();
}

bool Game::evalCondition(const Condition& c) const {
    switch (c.type) {
        case Condition::Type::Flag:
            return getFlag(c.key);
        case Condition::Type::NotFlag:
            return !getFlag(c.key);
        case Condition::Type::HasItem:
            return hasItem(c.key);
        case Condition::Type::NotHasItem:
            return !hasItem(c.key);
        case Condition::Type::HasAllItems:
            for (const auto& id : c.list) {
                if (!hasItem(id)) return false;
            }
            return true;
        case Condition::Type::HasAnyItem:
            for (const auto& id : c.list) {
                if (hasItem(id)) return true;
            }
            return false;
        case Condition::Type::CounterMod:
            return c.intA > 0 && (getCounter(c.key) % c.intA) == c.intB;
        case Condition::Type::CounterEq:
            return getCounter(c.key) == c.intA;
        case Condition::Type::CounterGte:
            return getCounter(c.key) >= c.intA;
        case Condition::Type::CounterLte:
            return getCounter(c.key) <= c.intA;
        case Condition::Type::InMode:
            return c.key == modeToString(mode_);
        case Condition::Type::NotInMode:
            return c.key != modeToString(mode_);
    }
    return true;
}

bool Game::evalConditions(const std::vector<Condition>& conds) const {
    for (const auto& c : conds) {
        if (!evalCondition(c)) return false;
    }
    return true;
}

void Game::executeAction(const Action& act) {
    switch (act.type) {
        case Action::Type::Say:
            sayAsActor(act.speaker.empty() ? pack_.playerActorId : act.speaker,
                       act.text, act.overridePos, act.x, act.y, act.duration);
            break;

        case Action::Type::SayMissingItems: {
            std::string msg = act.prefix;
            bool first = true;
            for (const auto& pair : act.missingItems) {
                if (!hasItem(pair.first)) {
                    if (!first) msg += ", ";
                    msg += pair.second;
                    first = false;
                }
            }
            msg += act.suffix;
            sayAsActor(act.speaker.empty() ? pack_.playerActorId : act.speaker, msg);
            break;
        }

        case Action::Type::AddItem:
            addItem(act.target);
            break;

        case Action::Type::RemoveItem:
            removeItem(act.target);
            break;

        case Action::Type::SetFlag:
            setFlag(act.target, act.boolVal);
            break;

        case Action::Type::IncCounter:
            incCounter(act.target);
            break;

        case Action::Type::PlaySfx:
            audio_.playSfx(act.sfx);
            break;

        case Action::Type::SetMusic:
            audio_.setTrack(act.music);
            break;

        case Action::Type::EnterScene:
            enterScene(act.target, act.x, act.y, false, act.boolVal);
            break;

        case Action::Type::StartDialogue:
            startDialogue(act.target);
            break;

        case Action::Type::OpenDialogueNode:
            if (!speechQueue_.empty()) {
                afterSpeechOpenDialogue_ = true;
                afterSpeechDialogue_ = act.target;
                afterSpeechNode_ = act.subTarget;
            } else {
                openDialogueNode(act.target, act.subTarget);
            }
            break;

        case Action::Type::StartDuel:
            if (!speechQueue_.empty()) {
                afterSpeechStartDuel_ = true;
            } else {
                startDuel();
            }
            break;

        case Action::Type::TriggerEnding:
            if (!speechQueue_.empty()) {
                afterSpeechTriggerEnding_ = true;
            } else {
                mode_ = ScreenMode::Ending;
                audio_.setTrack(pack_.victoryMusic);
                audio_.playSfx(SfxId::Fanfare);
            }
            break;

        case Action::Type::TriggerHotspot:
            executeHotspotAction(act.target, act.verb, act.subTarget);
            break;

        case Action::Type::If:
            if (evalConditions(act.when)) {
                executeActions(act.thenActions);
            } else {
                executeActions(act.elseActions);
            }
            break;
    }
}

void Game::executeActions(const std::vector<Action>& acts) {
    for (const auto& act : acts) {
        executeAction(act);
    }
}

// ============================================================================
// SPEECH QUEUE
// ============================================================================
void Game::say(const std::string& text, int x, int y, Color col,
               const std::string& portraitActorId, bool portraitRight, float dur) {
    SpeechLine sl;
    sl.text = text;
    sl.anchorX = x;
    sl.anchorY = y;
    sl.color = col;
    sl.portraitActorId = portraitActorId;
    sl.portraitRight = portraitRight;
    if (dur <= 0.0f) {
        size_t charCount = 0;
        for (unsigned char c : text) {
            if ((c & 0xC0u) != 0x80u) ++charCount;
        }
        sl.duration = std::clamp(2.8f + static_cast<float>(charCount) * 0.075f, 3.6f, 12.0f);
    } else {
        sl.duration = dur;
    }
    speechQueue_.push_back(sl);
    if (speechQueue_.size() == 1) {
        speechTimer_ = sl.duration;
        audio_.playSfx(SfxId::Talk);
    }
}

void Game::sayAsActor(const std::string& actorId, const std::string& text,
                      bool overridePos, float ox, float oy, float dur) {
    const ActorDef* act = findActor(actorId);
    if (!act) {
        say(text,
            overridePos ? static_cast<int>(ox) : static_cast<int>(playerX_),
            overridePos ? static_cast<int>(oy) : static_cast<int>(playerY_) - 52,
            COL_WHITE, "", false, dur);
        return;
    }

    int sx = static_cast<int>(playerX_);
    int sy = static_cast<int>(playerY_) + act->speechOffsetY;
    if (overridePos) {
        sx = static_cast<int>(ox);
        sy = static_cast<int>(oy);
    } else if (actorId != pack_.playerActorId) {
        if (act->hasFixedSpeechPos) {
            sx = act->speechX;
            sy = act->speechY;
        } else if (const SceneDef* sc = currentScene()) {
            for (const auto& p : sc->actors) {
                if (p.actorId == actorId && evalConditions(p.when)) {
                    sx = static_cast<int>(p.x);
                    sy = static_cast<int>(p.y) + act->speechOffsetY;
                    break;
                }
            }
        }
    }

    std::string portId = act->portraitFile.empty() ? "" : act->id;
    say(text, sx, sy, act->speechColor, portId, act->portraitRight, dur);
}

// ============================================================================
// NAVIGATION & INTERACTIONS
// ============================================================================
void Game::enterScene(const std::string& sceneId, float spawnX, float spawnY,
                      bool immediate, bool spawnFacingLeft) {
    auto it = pack_.scenes.find(sceneId);
    if (it == pack_.scenes.end()) {
        std::fprintf(stderr, "[engine] Unknown scene '%s'\n", sceneId.c_str());
        return;
    }

    if (immediate) {
        currentSceneId_ = sceneId;
        const SceneDef& scene = it->second;
        Point safe = clampToWalkable(scene, spawnX, spawnY);
        playerX_ = safe.x;
        playerY_ = safe.y;
        facingLeft_ = spawnFacingLeft;
        walkWaypoints_.clear();
        walking_ = false;
        walkAnim_ = 0.0f;
        lastWalkCycleStep_ = -1;
        pendingHotspotId_.clear();
        pendingItem_.clear();
        speechQueue_.clear();
        afterSpeechOpenDialogue_ = false;
        afterSpeechStartDuel_ = false;
        activeChoices_.clear();
        if (mode_ == ScreenMode::Dialogue) mode_ = ScreenMode::Playing;
        activeVerb_ = Verb::WalkTo;
        selectedItem_.clear();
        transitionAlpha_ = 0.0f;
        transitionDir_ = 0;
        audio_.setTrack(scene.music);
        spawnAmbientParticles(scene);
    } else {
        pendingSceneId_ = sceneId;
        pendingSpawnX_ = spawnX;
        pendingSpawnY_ = spawnY;
        pendingSpawnFacingLeft_ = spawnFacingLeft;
        transitionDir_ = 1;
        walking_ = false;
        walkWaypoints_.clear();
        pendingHotspotId_.clear();
        pendingItem_.clear();
        audio_.playSfx(SfxId::Door);
    }
}

void Game::startWalkTo(float tx, float ty, const std::string& pendingHotspot,
                       Verb pendingVerb, const std::string& pendingItem) {
    const SceneDef* sc = currentScene();
    if (!sc) return;
    const SceneDef& scene = *sc;

    Point start{playerX_, playerY_};
    Point dest = clampToWalkable(scene, tx, ty);

    walkWaypoints_.clear();
    if (isSegmentWalkable(scene, start, dest)) {
        walkWaypoints_.push_back(dest);
    } else {
        bool routed = false;
        float bestCost = 1e18f;
        Point bestHub{};
        for (const auto& hub : scene.navWaypoints) {
            if (isSegmentWalkable(scene, start, hub) && isSegmentWalkable(scene, hub, dest)) {
                float c = std::sqrt(distSq(start, hub)) + std::sqrt(distSq(hub, dest));
                if (c < bestCost) {
                    bestCost = c;
                    bestHub = hub;
                    routed = true;
                }
            }
        }
        if (routed) {
            walkWaypoints_.push_back(bestHub);
            walkWaypoints_.push_back(dest);
        } else {
            bool bridged = false;
            Point h1{}, h2{};
            for (const auto& a : scene.navWaypoints) {
                if (!isSegmentWalkable(scene, start, a)) continue;
                for (const auto& b : scene.navWaypoints) {
                    if (!isSegmentWalkable(scene, a, b) || !isSegmentWalkable(scene, b, dest)) continue;
                    float c = std::sqrt(distSq(start, a)) + std::sqrt(distSq(a, b)) + std::sqrt(distSq(b, dest));
                    if (c < bestCost) {
                        bestCost = c;
                        h1 = a;
                        h2 = b;
                        bridged = true;
                    }
                }
            }
            if (bridged) {
                walkWaypoints_.push_back(h1);
                walkWaypoints_.push_back(h2);
                walkWaypoints_.push_back(dest);
            } else {
                walkWaypoints_.push_back(dest);
            }
        }
    }

    pendingHotspotId_ = pendingHotspot;
    pendingVerb_ = pendingVerb;
    pendingItem_ = pendingItem;
    walking_ = true;
    lastWalkCycleStep_ = -1;

    if (!walkWaypoints_.empty() && std::fabs(walkWaypoints_.front().x - playerX_) > 1.0f) {
        facingLeft_ = (walkWaypoints_.front().x < playerX_);
    }
}

void Game::executeItemCombine(const std::string& itemA, const std::string& itemB) {
    bool matched = false;
    for (const auto& combo : pack_.combinations) {
        bool pairMatches = (combo.itemA == itemA && combo.itemB == itemB) ||
                           (combo.itemA == itemB && combo.itemB == itemA);
        if (pairMatches && evalConditions(combo.when)) {
            executeActions(combo.actions);
            matched = true;
            break;
        }
    }
    if (!matched) {
        sayAsActor(pack_.playerActorId, pack_.defaults.defaultCombine);
    }
    activeVerb_ = Verb::WalkTo;
    selectedItem_.clear();
}

void Game::executeHotspotAction(const std::string& hid, Verb v, const std::string& used) {
    const SceneDef* sc = currentScene();
    if (!sc) return;

    const HotspotDef* hs = findHotspot(*sc, hid);
    if (hs) {
        if (hs->faceDir < 0) facingLeft_ = true;
        else if (hs->faceDir > 0) facingLeft_ = false;
        else {
            float cx = hs->box.x + hs->box.w * 0.5f;
            if (std::fabs(cx - playerX_) > 2.0f) facingLeft_ = (cx < playerX_);
        }
    }

    activeVerb_ = Verb::WalkTo;
    selectedItem_.clear();

    if (!hs) {
        sayAsActor(pack_.playerActorId, pack_.defaults.defaultAction);
        return;
    }

    // 1. Evaluate custom hotspot interaction rules top-to-bottom
    for (const auto& rule : hs->interactions) {
        // Match verb
        if (!rule.verbs.empty()) {
            if (std::find(rule.verbs.begin(), rule.verbs.end(), v) == rule.verbs.end()) continue;
        }
        // Match item
        if (!rule.items.empty()) {
            bool itemOk = false;
            for (const auto& req : rule.items) {
                if (req == "*" || req == used) { itemOk = true; break; }
                if (req == "none" && used.empty()) { itemOk = true; break; }
                if (req == "any_item" && !used.empty()) { itemOk = true; break; }
            }
            if (!itemOk) continue;
        }
        // Match conditions
        if (!evalConditions(rule.when)) continue;

        executeActions(rule.actions);
        return;
    }

    // 2. Built-in exit handling (guards LookAt / Close / PickUp / TalkTo / Item Use!)
    if (hs->exit.enabled) {
        if (!used.empty()) {
            sayAsActor(pack_.playerActorId, pack_.defaults.defaultExitItem);
            return;
        }
        if (v == Verb::LookAt) {
            sayAsActor(pack_.playerActorId, hs->exit.lookText);
            return;
        }
        if (v == Verb::Close) {
            sayAsActor(pack_.playerActorId, pack_.defaults.defaultExitClose);
            return;
        }
        if (v == Verb::PickUp) {
            sayAsActor(pack_.playerActorId, pack_.defaults.defaultExitPickup);
            return;
        }
        if (v == Verb::TalkTo) {
            sayAsActor(pack_.playerActorId, pack_.defaults.defaultExitTalk);
            return;
        }
        enterScene(hs->exit.targetScene, hs->exit.spawnX, hs->exit.spawnY, false, hs->exit.facingLeft);
        return;
    }

    sayAsActor(pack_.playerActorId, pack_.defaults.defaultAction);
}

// ============================================================================
// DATA-DRIVEN BRANCHING DIALOGUE SYSTEM
// ============================================================================
void Game::startDialogue(const std::string& dialogueId) {
    auto it = pack_.dialogues.find(dialogueId);
    if (it == pack_.dialogues.end()) {
        std::fprintf(stderr, "[engine] Unknown dialogue '%s'\n", dialogueId.c_str());
        return;
    }
    const DialogueDef& dlg = it->second;
    activeDialogueId_ = dlg.id;
    activeNodeId_ = dlg.rootNode;
    selectedChoice_ = 0;

    for (const auto& rule : dlg.onStart) {
        if (!evalConditions(rule.when)) continue;
        executeActions(rule.actions);
        if (!rule.openNode.empty()) {
            if (!speechQueue_.empty()) {
                afterSpeechOpenDialogue_ = true;
                afterSpeechDialogue_ = dlg.id;
                afterSpeechNode_ = rule.openNode;
            } else {
                openDialogueNode(dlg.id, rule.openNode);
            }
        }
        return;
    }

    openDialogueNode(dlg.id, dlg.rootNode);
}

void Game::openDialogueNode(const std::string& dialogueId, const std::string& nodeId) {
    auto it = pack_.dialogues.find(dialogueId);
    if (it == pack_.dialogues.end()) return;
    const DialogueDef& dlg = it->second;
    auto nit = dlg.nodes.find(nodeId);
    if (nit == dlg.nodes.end()) {
        mode_ = ScreenMode::Playing;
        return;
    }

    activeDialogueId_ = dlg.id;
    activeNodeId_ = nodeId;
    activeChoices_.clear();
    selectedChoice_ = 0;

    for (const auto& ch : nit->second.choices) {
        if (evalConditions(ch.when)) {
            activeChoices_.push_back(ch);
        }
    }

    if (activeChoices_.empty()) {
        mode_ = ScreenMode::Playing;
    } else {
        mode_ = ScreenMode::Dialogue;
    }
}

void Game::onDialogueSelect(int index) {
    if (mode_ == ScreenMode::Duel) {
        handleDuelChoice(index >= 0 ? index : selectedChoice_);
        return;
    }
    if (mode_ != ScreenMode::Dialogue || activeChoices_.empty()) return;
    int idx = (index >= 0) ? index : selectedChoice_;
    if (idx < 0 || idx >= static_cast<int>(activeChoices_.size())) return;

    audio_.playSfx(SfxId::Click);
    DialogueChoiceDef choice = activeChoices_[idx];
    std::string dlgId = activeDialogueId_;
    mode_ = ScreenMode::Playing;
    activeChoices_.clear();

    executeActions(choice.actions);

    if (!choice.nextNode.empty() && !afterSpeechStartDuel_ && !afterSpeechTriggerEnding_) {
        if (!speechQueue_.empty()) {
            afterSpeechOpenDialogue_ = true;
            afterSpeechDialogue_ = dlgId;
            afterSpeechNode_ = choice.nextNode;
        } else {
            openDialogueNode(dlgId, choice.nextNode);
        }
    }
}

// ============================================================================
// DATA-DRIVEN INSULT SWORD-FIGHTING DUEL
// ============================================================================
void Game::startDuel() {
    if (!pack_.duel.enabled || pack_.duel.bouts.empty()) return;
    mode_ = ScreenMode::Duel;
    duelRound_ = 0;
    duelScore_ = 0;
    duelOutcome_ = 0;
    duelClashTimer_ = 0.0f;
    duelClashDir_ = 0;
    duelAwaitingChoice_ = false;
    playerX_ = pack_.duel.playerX;
    playerY_ = pack_.duel.playerY;
    facingLeft_ = false;
    audio_.setTrack(pack_.duel.music);
    audio_.playSfx(SfxId::SwordClash);
    presentDuelRound();
}

void Game::presentDuelRound() {
    if (pack_.duel.bouts.empty()) return;
    const auto& bout = pack_.duel.bouts[duelRound_ % pack_.duel.bouts.size()];
    duelOptions_.clear();
    bool hasRight = bout.requiresFlag.empty() || getFlag(bout.requiresFlag);

    int slot = (duelRound_ * 2 + 1) % 3;
    duelCorrectIdx_ = hasRight ? slot : -1;

    int wrongIdx = 0;
    for (int i = 0; i < 3; ++i) {
        if (i == slot && hasRight) {
            duelOptions_.push_back(bout.correctComeback);
        } else if (wrongIdx < static_cast<int>(bout.wrongComebacks.size())) {
            duelOptions_.push_back(bout.wrongComebacks[wrongIdx++]);
        } else {
            duelOptions_.push_back(pack_.duel.fallbackWrongComeback);
        }
    }
    selectedChoice_ = 0;
    duelAwaitingChoice_ = true;
    sayAsActor(pack_.duel.opponentActor, bout.insult);
}

void Game::handleDuelChoice(int idx) {
    if (!duelAwaitingChoice_ || idx < 0 || idx >= static_cast<int>(duelOptions_.size())) return;
    duelAwaitingChoice_ = false;
    speechQueue_.clear();

    sayAsActor(pack_.playerActorId, duelOptions_[idx]);
    audio_.playSfx(SfxId::SwordClash);

    if (idx == duelCorrectIdx_) {
        duelScore_++;
        duelClashDir_ = 1;
        duelClashTimer_ = 0.70f;
        audio_.playSfx(SfxId::SwordWin);
        if (duelScore_ >= pack_.duel.winScore) {
            duelOutcome_ = 1;
            for (const auto& line : pack_.duel.winSpeech) {
                sayAsActor(pack_.duel.opponentActor, line);
            }
            return;
        } else if (!pack_.duel.hitSpeech.empty()) {
            sayAsActor(pack_.duel.opponentActor, pack_.duel.hitSpeech[duelRound_ % pack_.duel.hitSpeech.size()]);
        }
    } else {
        duelScore_--;
        duelClashDir_ = -1;
        duelClashTimer_ = 0.70f;
        audio_.playSfx(SfxId::SwordLose);
        if (duelScore_ <= pack_.duel.loseScore) {
            duelOutcome_ = -1;
            for (const auto& line : pack_.duel.loseSpeech) {
                sayAsActor(pack_.duel.opponentActor, line);
            }
            return;
        } else if (!pack_.duel.missSpeech.empty()) {
            sayAsActor(pack_.duel.opponentActor, pack_.duel.missSpeech[duelRound_ % pack_.duel.missSpeech.size()]);
        }
    }

    duelRound_++;
}

void Game::finishDuelOutcome() {
    if (const SceneDef* sc = currentScene()) {
        Point safe = clampToWalkable(*sc, pack_.duel.playerX + duelScore_ * 5.0f, pack_.duel.playerY);
        playerX_ = safe.x;
        playerY_ = safe.y;
    }
    facingLeft_ = false;

    int outcome = duelOutcome_;
    duelOutcome_ = 0;
    mode_ = ScreenMode::Playing;
    audio_.setTrack(pack_.duel.returnMusic);

    if (outcome > 0) {
        executeActions(pack_.duel.onWinActions);
    } else if (outcome < 0) {
        executeActions(pack_.duel.onLoseActions);
    }
}

void Game::onHint() {
    if (mode_ != ScreenMode::Playing || transitionDir_ != 0) return;
    audio_.playSfx(SfxId::Hover);
    for (const auto& hr : pack_.hints) {
        if (evalConditions(hr.when)) {
            sayAsActor(hr.speaker.empty() ? pack_.playerActorId : hr.speaker, hr.text);
            return;
        }
    }
    sayAsActor(pack_.playerActorId, pack_.defaults.defaultHint);
}

void Game::debugStartDuelForCapture() {
    if (!pack_.duel.enabled) return;
    for (const auto& b : pack_.duel.bouts) {
        if (!b.requiresFlag.empty()) setFlag(b.requiresFlag, true);
    }
    if (!pack_.duel.sceneId.empty()) {
        enterScene(pack_.duel.sceneId, pack_.duel.playerX, pack_.duel.playerY, true, false);
    }
    startDuel();
    duelClashTimer_ = 0.45f;
    duelClashDir_ = 1;
}

void Game::debugTriggerEndingForCapture() {
    speechQueue_.clear();
    mode_ = ScreenMode::Ending;
    audio_.setTrack(pack_.victoryMusic);
}

// ============================================================================
// SAVE / LOAD & AUTOSAVE (Nintendo Switch sdmc:/switch/<id>/save.json & macOS)
// ============================================================================
static std::string jsonEscapeStr(const std::string& s) {
    std::string out;
    out.reserve(s.size() + 8);
    for (unsigned char c : s) {
        switch (c) {
            case '"':  out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:   out.push_back(static_cast<char>(c)); break;
        }
    }
    return out;
}

std::string Game::saveFilePath() const {
    std::string id = pack_.id.empty() ? "velvet_cove" : pack_.id;
#ifdef __SWITCH__
    return "sdmc:/switch/" + id + "/save.json";
#elif defined(__EMSCRIPTEN__)
    return "/saves/" + id + ".json";
#else
    return "saves/" + id + ".json";
#endif
}

bool Game::hasSaveFile() const {
    std::ifstream f(saveFilePath());
    return f.good();
}

void Game::refreshSaveStatus() {
    hasSave_ = hasSaveFile();
    titleSelectedBtn_ = 0;
}

void Game::showToast(const std::string& msg, float duration) {
    toastText_ = msg;
    toastTimer_ = duration;
}

bool Game::saveGame(bool silent) {
    std::string id = pack_.id.empty() ? "velvet_cove" : pack_.id;
#ifdef __SWITCH__
    mkdir("sdmc:/switch", 0755);
    mkdir(("sdmc:/switch/" + id).c_str(), 0755);
#elif defined(__EMSCRIPTEN__)
    mkdir("/saves", 0755);
#else
    mkdir("saves", 0755);
#endif

    std::ostringstream ss;
    ss << "{\n";
    ss << "  \"version\": 1,\n";
    ss << "  \"gameId\": \"" << jsonEscapeStr(id) << "\",\n";
    ss << "  \"scene\": \"" << jsonEscapeStr(currentSceneId_) << "\",\n";
    ss << "  \"playerX\": " << playerX_ << ",\n";
    ss << "  \"playerY\": " << playerY_ << ",\n";
    ss << "  \"facingLeft\": " << (facingLeft_ ? "true" : "false") << ",\n";

    ss << "  \"inventory\": [";
    for (size_t i = 0; i < inventory_.size(); ++i) {
        if (i > 0) ss << ", ";
        ss << "\"" << jsonEscapeStr(inventory_[i]) << "\"";
    }
    ss << "],\n";

    ss << "  \"flags\": {";
    bool first = true;
    for (const auto& kv : flags_) {
        if (!first) ss << ",";
        first = false;
        ss << "\n    \"" << jsonEscapeStr(kv.first) << "\": " << (kv.second ? "true" : "false");
    }
    if (!first) ss << "\n  ";
    ss << "},\n";

    ss << "  \"counters\": {";
    first = true;
    for (const auto& kv : counters_) {
        if (!first) ss << ",";
        first = false;
        ss << "\n    \"" << jsonEscapeStr(kv.first) << "\": " << kv.second;
    }
    if (!first) ss << "\n  ";
    ss << "}\n";
    ss << "}\n";

    std::string payload = ss.str();
    std::string path = saveFilePath();
    std::ofstream out(path, std::ios::out | std::ios::trunc);
    if (!out.is_open()) {
        if (!silent) showToast("Erreur sauvegarde!", 2.4f);
        return false;
    }
    out << payload;
    out.flush();
    bool ok = out.good();
    out.close();

    if (ok) {
#ifdef __EMSCRIPTEN__
        vcWebPersistSave(id.c_str(), payload.c_str());
#endif
        hasSave_ = true;
        if (!silent) {
            audio_.playSfx(SfxId::Pickup);
            showToast(pack_.ui.toastSaved, 2.2f);
        }
    }
    return ok;
}

bool Game::loadGame() {
    std::string path = saveFilePath();
    std::ifstream in(path);
    if (!in.is_open()) {
        hasSave_ = false;
        showToast(pack_.ui.toastNoSave, 2.0f);
        return false;
    }
    JsonValue root;
    std::string err;
    if (!parseJsonFile(path, root, err) || !root.isObject()) {
        showToast(pack_.ui.toastNoSave, 2.0f);
        return false;
    }

    std::string sceneId = root.getString("scene", pack_.startSceneId);
    if (pack_.scenes.find(sceneId) == pack_.scenes.end()) {
        sceneId = pack_.startSceneId;
    }
    float px = root.getFloat("playerX", pack_.startSpawnX);
    float py = root.getFloat("playerY", pack_.startSpawnY);
    bool fl = root.getBool("facingLeft", pack_.startFacingLeft);

    bool prevAuto = autosaveEnabled_;
    autosaveEnabled_ = false;
    resetNewGame();

    if (const JsonValue* inv = root.get("inventory"); inv && inv->isArray()) {
        for (const auto& item : inv->arrVal) {
            if (item.isString() && pack_.items.find(item.strVal) != pack_.items.end()) {
                if (!hasItem(item.strVal)) inventory_.push_back(item.strVal);
            }
        }
    }
    if (const JsonValue* flg = root.get("flags"); flg && flg->isObject()) {
        for (const auto& kv : flg->objVal) {
            flags_[kv.first] = kv.second.asBool(false);
        }
    }
    if (const JsonValue* cnt = root.get("counters"); cnt && cnt->isObject()) {
        for (const auto& kv : cnt->objVal) {
            counters_[kv.first] = kv.second.asInt(0);
        }
    }

    mode_ = ScreenMode::Playing;
    prePauseMode_ = ScreenMode::Playing;
    enterScene(sceneId, px, py, true, fl);
    autosaveEnabled_ = prevAuto;
    hasSave_ = true;
    audio_.playSfx(SfxId::Fanfare);
    showToast(pack_.ui.toastLoaded, 2.4f);
    return true;
}

// ============================================================================
// AUTOMATED MODULAR QA REGRESSION SUITE (--qa-test)
// ============================================================================
bool Game::runAutomatedQaTests() {
    bool prevAuto = autosaveEnabled_;
    autosaveEnabled_ = false;
    int failures = 0;
    auto check = [&](bool cond, const char* msg) {
        if (!cond) {
            std::fprintf(stderr, "[QA FAIL] %s\n", msg);
            ++failures;
        } else {
            std::fprintf(stderr, "[QA PASS] %s\n", msg);
        }
    };

    resetNewGame();
    mode_ = ScreenMode::Playing;

    // 1. Generic structural integrity across ALL scenes in ANY game pack
    int walkTargetFailures = 0;
    int exitTargetFailures = 0;
    for (const auto& sid : pack_.sceneOrder) {
        const auto& scene = pack_.scenes.at(sid);
        for (const auto& hs : scene.hotspots) {
            if (!isPointWalkable(scene, static_cast<float>(hs.walkX), static_cast<float>(hs.walkY))) {
                std::fprintf(stderr, "[QA FAIL] Hotspot '%s' walkTo (%d,%d) not walkable in scene '%s'\n",
                             hs.id.c_str(), hs.walkX, hs.walkY, sid.c_str());
                ++walkTargetFailures;
            }
            if (hs.exit.enabled && pack_.scenes.find(hs.exit.targetScene) == pack_.scenes.end()) {
                std::fprintf(stderr, "[QA FAIL] Exit '%s' points to missing scene '%s'\n",
                             hs.id.c_str(), hs.exit.targetScene.c_str());
                ++exitTargetFailures;
            }
        }
    }
    failures += walkTargetFailures + exitTargetFailures;
    check(walkTargetFailures == 0, "All scene hotspot walk targets lie strictly inside walkable areas");
    check(exitTargetFailures == 0, "All scene exit targets reference valid scenes");

    // 2. Pack-specific end-to-end walkthroughs
    if (pack_.id == "velvet_cove") {
        enterScene("overlook", 124.0f, 154.0f, true, false);
        startWalkTo(330.0f, 100.0f);
        for (int i = 0; i < 180; ++i) update(1.0f / 60.0f);
        check(isPointWalkable(pack_.scenes.at("overlook"), playerX_, playerY_), "Overlook cliff click keeps Julian on cliff terrace");

        enterScene("tavern", 118.0f, 154.0f, true, false);
        startWalkTo(40.0f, 156.0f);
        for (int i = 0; i < 180; ++i) update(1.0f / 60.0f);
        check(isPointWalkable(pack_.scenes.at("tavern"), playerX_, playerY_), "Tavern round-table click keeps Julian outside table");

        enterScene("voodoo", 70.0f, 152.0f, true, false);
        startWalkTo(240.0f, 118.0f);
        for (int i = 0; i < 180; ++i) update(1.0f / 60.0f);
        check(isPointWalkable(pack_.scenes.at("voodoo"), playerX_, playerY_), "Voodoo altar-table click keeps Julian outside altar");

        enterScene("pier", 96.0f, 156.0f, true, false);
        startWalkTo(35.0f, 120.0f);
        for (int i = 0; i < 180; ++i) update(1.0f / 60.0f);
        check(isPointWalkable(pack_.scenes.at("pier"), playerX_, playerY_), "Pier chest/water click keeps Julian on wooden deck");

        enterScene("overlook", 124.0f, 154.0f, true, false);
        moveCursorTo(214.0f, 118.0f);
        const auto* hibHs = findHotspot(pack_.scenes.at("overlook"), "hibiscus");
        std::string expectedSent = verbLabel(Verb::PickUp) + " " + (hibHs ? hibHs->name : "");
        check(buildSentence() == expectedSent, "Sentence bar shows default verb on hovered hotspot");

        executeHotspotAction("to_tavern", Verb::LookAt, "");
        check(transitionDir_ == 0 && currentSceneId_ == "overlook", "LookAt on room exit describes exit instead of leaving");

        // Full End-to-End Act I Playthrough
        resetNewGame();
        mode_ = ScreenMode::Playing;
        executeHotspotAction("hibiscus", Verb::PickUp, "");
        check(hasItem("moonbloom"), "Picked up Moonbloom Hibiscus");

        enterScene("tavern", 118.0f, 154.0f, true, false);
        executeHotspotAction("mug", Verb::PickUp, "");
        executeHotspotAction("barrel", Verb::Use, "brass_mug");
        check(hasItem("spiced_grog"), "Filled Brass Mug with Spiced Amber Grog");

        executeHotspotAction("scarlett", Verb::Give, "spiced_grog");
        check(mode_ == ScreenMode::Playing, "Unexpected item on Scarlett stays in Playing mode with fallback quip");

        enterScene("voodoo", 70.0f, 152.0f, true, false);
        executeHotspotAction("mirror", Verb::PickUp, "");
        executeHotspotAction("oil", Verb::PickUp, "");
        executeHotspotAction("cauldron", Verb::Use, "moonbloom");
        check(hasItem("velvet_elixir") && hasItem("cinnamon_oil") && getFlag("elixir_brewed"),
              "Brewed Velvet Elixir while retaining Cinnamon Oil");

        enterScene("pier", 44.0f, 158.0f, true, false);
        executeHotspotAction("lorenzo", Verb::Use, "silver_mirror");
        check(hasItem("rusty_key"), "Distracted Lorenzo with Mirror and got Rusty Key");
        executeItemCombine("cinnamon_oil", "rusty_key");
        check(hasItem("oiled_key"), "Combined Cinnamon Oil + Rusty Key -> Oiled Skeleton Key");
        executeHotspotAction("chest", Verb::Use, "oiled_key");
        check(getFlag("chest_unlocked") && getFlag("learned_comeback_scarlett") && getFlag("learned_comeback_isolde"),
              "Unlocked Smuggler's Chest and learned all duel comebacks");

        startDuel();
        for (int k = 0; k < 2; ++k) {
            int wrong = (duelCorrectIdx_ == 0) ? 1 : 0;
            handleDuelChoice(wrong);
            for (int f = 0; f < 1000 && !duelAwaitingChoice_ && mode_ == ScreenMode::Duel; ++f) update(1.0f / 60.0f);
        }
        check(mode_ == ScreenMode::Playing && !getFlag("won_duel"), "Duel loss exits cleanly back to Pier");

        startDuel();
        for (int k = 0; k < 3; ++k) {
            handleDuelChoice(duelCorrectIdx_);
            for (int f = 0; f < 1200 && !duelAwaitingChoice_ && mode_ == ScreenMode::Duel; ++f) update(1.0f / 60.0f);
        }
        check(mode_ == ScreenMode::Playing && getFlag("won_duel") && hasItem("signet_ring"),
              "Duel victory transitions cleanly and awards Lorenzo's Signet Ring");

        enterScene("tavern", 118.0f, 154.0f, true, false);
        executeHotspotAction("scarlett", Verb::Give, "velvet_elixir");
        for (int f = 0; f < 1500 && mode_ != ScreenMode::Ending; ++f) update(1.0f / 60.0f);
        check(getFlag("got_charter") && mode_ == ScreenMode::Ending,
              "Handing Elixir + Ring to Scarlett awards Charter and reaches Act I Ending!");
    } else if (pack_.id == "starter_template") {
        // Verify tilemap collision blocks water/wall tiles and allows walkable dock tiles
        const auto& dock = pack_.scenes.at("harbor_dock");
        check(!isPointWalkable(dock, 16.0f, 40.0f), "Tilemap solid/water tiles block walking");
        check(isPointWalkable(dock, 120.0f, 136.0f), "Tilemap deck tiles allow walking");

        executeHotspotAction("lantern_crate", Verb::PickUp, "");
        check(hasItem("brass_key"), "Picked up Brass Key from custom object");

        speechQueue_.clear();
        executeHotspotAction("lighthouse_keeper", Verb::TalkTo, "");
        for (int f = 0; f < 1000 && mode_ != ScreenMode::Dialogue; ++f) update(1.0f / 60.0f);
        check(mode_ == ScreenMode::Dialogue, "Custom NPC opens JSON dialogue tree");
        onDialogueSelect(0);
        for (int f = 0; f < 600 && !speechQueue_.empty(); ++f) update(1.0f / 60.0f);

        enterScene("lighthouse_interior", 88.0f, 144.0f, true, false);
        executeHotspotAction("beacon_switch", Verb::Use, "brass_key");
        for (int f = 0; f < 1200 && mode_ != ScreenMode::Ending; ++f) update(1.0f / 60.0f);
        check(getFlag("beacon_lit") && mode_ == ScreenMode::Ending,
              "Starter template puzzle reaches ending cleanly!");
    }

    std::fprintf(stderr, "=== QA REGRESSION COMPLETE (%s): %d failure(s) ===\n", pack_.id.c_str(), failures);
    autosaveEnabled_ = prevAuto;
    return failures == 0;
}

} // namespace vc
