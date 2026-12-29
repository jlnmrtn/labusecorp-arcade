#include "game_data.hpp"
#include "json.hpp"

#include <cstdio>
#include <cstdlib>

namespace vc {

namespace {

bool fileExists(const std::string& path) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) return false;
    std::fclose(f);
    return true;
}

std::string joinPath(const std::string& base, const std::string& rel) {
    if (rel.empty()) return "";
    if (base.empty()) return rel;
    if (base.back() == '/' || base.back() == ':') {
        if (base.back() == ':') return base + "/" + rel;
        return base + rel;
    }
    return base + "/" + rel;
}

Color parseColor(const JsonValue* v, Color def) {
    if (!v || !v->isArray() || v->arrVal.size() < 3) return def;
    Color c;
    c.r = static_cast<uint8_t>(v->arrVal[0].asInt(def.r));
    c.g = static_cast<uint8_t>(v->arrVal[1].asInt(def.g));
    c.b = static_cast<uint8_t>(v->arrVal[2].asInt(def.b));
    c.a = (v->arrVal.size() >= 4) ? static_cast<uint8_t>(v->arrVal[3].asInt(255)) : 255;
    return c;
}

Rect parseRect(const JsonValue* v) {
    Rect rc{};
    if (!v || !v->isArray() || v->arrVal.size() < 4) return rc;
    rc.x = v->arrVal[0].asInt(0);
    rc.y = v->arrVal[1].asInt(0);
    rc.w = v->arrVal[2].asInt(0);
    rc.h = v->arrVal[3].asInt(0);
    return rc;
}

std::vector<std::string> parseStringList(const JsonValue* v) {
    std::vector<std::string> res;
    if (!v) return res;
    if (v->isString()) {
        res.push_back(v->strVal);
    } else if (v->isArray()) {
        for (const auto& e : v->arrVal) {
            if (e.isString()) res.push_back(e.strVal);
        }
    }
    return res;
}

std::vector<int> parseIntList(const JsonValue* v) {
    std::vector<int> res;
    if (!v || !v->isArray()) return res;
    for (const auto& e : v->arrVal) {
        if (e.isNumber()) res.push_back(e.asInt(0));
    }
    return res;
}

Condition parseCondition(const JsonValue& j) {
    Condition c;
    if (j.has("flag")) {
        c.type = Condition::Type::Flag;
        c.key = j.getString("flag");
    } else if (j.has("notFlag")) {
        c.type = Condition::Type::NotFlag;
        c.key = j.getString("notFlag");
    } else if (j.has("hasItem")) {
        c.type = Condition::Type::HasItem;
        c.key = j.getString("hasItem");
    } else if (j.has("notHasItem")) {
        c.type = Condition::Type::NotHasItem;
        c.key = j.getString("notHasItem");
    } else if (j.has("hasAllItems")) {
        c.type = Condition::Type::HasAllItems;
        c.list = parseStringList(j.get("hasAllItems"));
    } else if (j.has("hasAnyItem")) {
        c.type = Condition::Type::HasAnyItem;
        c.list = parseStringList(j.get("hasAnyItem"));
    } else if (const JsonValue* cm = j.get("counterMod")) {
        c.type = Condition::Type::CounterMod;
        c.key = cm->getString("name");
        c.intA = cm->getInt("mod", 1);
        c.intB = cm->getInt("eq", 0);
    } else if (const JsonValue* ce = j.get("counterEq")) {
        c.type = Condition::Type::CounterEq;
        c.key = ce->getString("name");
        c.intA = ce->getInt("value", 0);
    } else if (const JsonValue* cg = j.get("counterGte")) {
        c.type = Condition::Type::CounterGte;
        c.key = cg->getString("name");
        c.intA = cg->getInt("value", 0);
    } else if (const JsonValue* cl = j.get("counterLte")) {
        c.type = Condition::Type::CounterLte;
        c.key = cl->getString("name");
        c.intA = cl->getInt("value", 0);
    } else if (j.has("inMode")) {
        c.type = Condition::Type::InMode;
        c.key = j.getString("inMode");
    } else if (j.has("notInMode")) {
        c.type = Condition::Type::NotInMode;
        c.key = j.getString("notInMode");
    }
    return c;
}

std::vector<Condition> parseConditions(const JsonValue* v) {
    std::vector<Condition> res;
    if (!v || !v->isArray()) return res;
    for (const auto& e : v->arrVal) {
        if (e.isObject()) res.push_back(parseCondition(e));
    }
    return res;
}

std::vector<Action> parseActions(const JsonValue* v);

Action parseAction(const JsonValue& j) {
    Action a;
    if (const JsonValue* say = j.get("say")) {
        a.type = Action::Type::Say;
        if (say->isString()) {
            a.text = say->strVal;
        } else if (say->isObject()) {
            a.speaker = say->getString("speaker");
            a.text = say->getString("text");
            a.duration = say->getFloat("duration", 0.0f);
            if (say->has("x") && say->has("y")) {
                a.overridePos = true;
                a.x = say->getFloat("x", 213.0f);
                a.y = say->getFloat("y", 80.0f);
            }
        }
    } else if (const JsonValue* sm = j.get("sayMissingItems")) {
        a.type = Action::Type::SayMissingItems;
        a.speaker = sm->getString("speaker");
        a.prefix = sm->getString("prefix");
        a.suffix = sm->getString("suffix", ".");
        if (const JsonValue* items = sm->get("items"); items && items->isArray()) {
            for (const auto& it : items->arrVal) {
                a.missingItems.push_back({it.getString("id"), it.getString("label")});
            }
        }
    } else if (j.has("addItem")) {
        a.type = Action::Type::AddItem;
        a.target = j.getString("addItem");
    } else if (j.has("removeItem")) {
        a.type = Action::Type::RemoveItem;
        a.target = j.getString("removeItem");
    } else if (const JsonValue* sf = j.get("setFlag")) {
        a.type = Action::Type::SetFlag;
        if (sf->isString()) {
            a.target = sf->strVal;
            a.boolVal = true;
        } else if (sf->isObject()) {
            a.target = sf->getString("name");
            a.boolVal = sf->getBool("value", true);
        }
    } else if (j.has("incCounter")) {
        a.type = Action::Type::IncCounter;
        a.target = j.getString("incCounter");
    } else if (j.has("playSfx")) {
        a.type = Action::Type::PlaySfx;
        a.sfx = sfxFromString(j.getString("playSfx"));
    } else if (j.has("setMusic")) {
        a.type = Action::Type::SetMusic;
        a.music = musicFromString(j.getString("setMusic"));
    } else if (const JsonValue* es = j.get("enterScene")) {
        a.type = Action::Type::EnterScene;
        a.target = es->getString("scene");
        if (const JsonValue* sp = es->get("spawn"); sp && sp->isArray() && sp->arrVal.size() >= 2) {
            a.x = sp->arrVal[0].asFloat(120.0f);
            a.y = sp->arrVal[1].asFloat(152.0f);
        }
        a.boolVal = es->getBool("facingLeft", false);
    } else if (j.has("startDialogue")) {
        a.type = Action::Type::StartDialogue;
        a.target = j.getString("startDialogue");
    } else if (const JsonValue* od = j.get("openDialogueNode")) {
        a.type = Action::Type::OpenDialogueNode;
        a.target = od->getString("dialogue");
        a.subTarget = od->getString("node", "root");
    } else if (j.has("startDuel")) {
        a.type = Action::Type::StartDuel;
    } else if (j.has("triggerEnding")) {
        a.type = Action::Type::TriggerEnding;
    } else if (const JsonValue* th = j.get("triggerHotspot")) {
        a.type = Action::Type::TriggerHotspot;
        a.target = th->getString("hotspot");
        a.verb = verbFromString(th->getString("verb", "use"), Verb::Use);
        a.subTarget = th->getString("item");
    } else if (const JsonValue* iff = j.get("if")) {
        a.type = Action::Type::If;
        a.when = parseConditions(iff->get("when"));
        a.thenActions = parseActions(iff->get("then"));
        a.elseActions = parseActions(iff->get("else"));
    }
    return a;
}

std::vector<Action> parseActions(const JsonValue* v) {
    std::vector<Action> res;
    if (!v || !v->isArray()) return res;
    for (const auto& e : v->arrVal) {
        if (e.isObject()) res.push_back(parseAction(e));
    }
    return res;
}

bool loadActorsFile(const std::string& path, GamePack& pack, std::string& err) {
    JsonValue root;
    if (!parseJsonFile(path, root, err)) return false;
    const JsonValue* arr = root.isArray() ? &root : root.get("actors");
    if (!arr || !arr->isArray()) return true;
    for (const auto& j : arr->arrVal) {
        ActorDef a;
        a.id = j.getString("id");
        if (a.id.empty()) continue;
        a.name = j.getString("name", a.id);
        a.spriteFile = j.getString("sprite");
        a.frameW = j.getInt("frameW", 28);
        a.frameH = j.getInt("frameH", 48);
        a.displayW = j.getInt("displayW", a.frameW);
        a.displayH = j.getInt("displayH", a.frameH);
        a.portraitFile = j.getString("portrait");
        a.speechColor = parseColor(j.get("speechColor"), COL_WHITE);
        a.borderColor = parseColor(j.get("borderColor"), COL_GOLD);
        a.portraitRight = j.getBool("portraitRight", true);
        a.idleFrame = j.getInt("idleFrame", 0);
        a.idleAltFrame = j.getInt("idleAltFrame", a.idleFrame);
        a.idleCyclePeriod = j.getFloat("idleCyclePeriod", 4.8f);
        a.idleAltThreshold = j.getFloat("idleAltThreshold", 4.0f);
        a.talkFrame = j.getInt("talkFrame", a.idleFrame);
        a.walkFrames = parseIntList(j.get("walkFrames"));
        if (a.walkFrames.empty()) a.walkFrames = {a.idleFrame};
        a.duelFrame = j.getInt("duelFrame", a.idleFrame);
        a.duelAttackFrame = j.getInt("duelAttackFrame", a.duelFrame);
        a.duelHitFrame = j.getInt("duelHitFrame", a.duelFrame);
        a.speechOffsetY = j.getInt("speechOffsetY", -52);
        if (const JsonValue* sp = j.get("speechPos"); sp && sp->isArray() && sp->arrVal.size() >= 2) {
            a.hasFixedSpeechPos = true;
            a.speechX = sp->arrVal[0].asInt(213);
            a.speechY = sp->arrVal[1].asInt(72);
        }
        pack.actors[a.id] = std::move(a);
    }
    return true;
}

bool loadItemsFile(const std::string& path, GamePack& pack, std::string& err) {
    JsonValue root;
    if (!parseJsonFile(path, root, err)) return false;
    if (const JsonValue* arr = root.get("items"); arr && arr->isArray()) {
        for (const auto& j : arr->arrVal) {
            ItemDef it;
            it.id = j.getString("id");
            if (it.id.empty()) continue;
            it.name = j.getString("name", it.id);
            it.iconFile = j.getString("icon");
            it.lookDesc = j.getString("lookDesc", "Looks interesting.");
            pack.items[it.id] = std::move(it);
        }
    }
    if (const JsonValue* combos = root.get("combinations"); combos && combos->isArray()) {
        for (const auto& j : combos->arrVal) {
            ItemCombinationDef c;
            const JsonValue* pair = j.get("items");
            if (!pair || !pair->isArray() || pair->arrVal.size() < 2) continue;
            c.itemA = pair->arrVal[0].asString();
            c.itemB = pair->arrVal[1].asString();
            c.when = parseConditions(j.get("when"));
            c.actions = parseActions(j.get("actions"));
            pack.combinations.push_back(std::move(c));
        }
    }
    return true;
}

bool loadTilesetsFile(const std::string& path, GamePack& pack, std::string& err) {
    JsonValue root;
    if (!parseJsonFile(path, root, err)) return false;
    const JsonValue* arr = root.isArray() ? &root : root.get("tilesets");
    if (!arr || !arr->isArray()) return true;
    for (const auto& j : arr->arrVal) {
        TilesetDef ts;
        ts.id = j.getString("id");
        if (ts.id.empty()) continue;
        ts.imageFile = j.getString("image");
        ts.tileW = j.getInt("tileW", 16);
        ts.tileH = j.getInt("tileH", 16);
        ts.columns = j.getInt("columns", 0);
        if (const JsonValue* tiles = j.get("tiles"); tiles && tiles->isObject()) {
            for (const auto& kv : tiles->objVal) {
                int tid = std::atoi(kv.first.c_str());
                if (tid <= 0) continue;
                TileMetaDef tm;
                tm.solid = kv.second.getBool("solid", false);
                tm.water = kv.second.getBool("water", false);
                if (const JsonValue* anim = kv.second.get("animated"); anim && anim->isObject()) {
                    tm.animFrames = parseIntList(anim->get("frames"));
                    tm.animFps = anim->getFloat("fps", 4.0f);
                }
                ts.tiles[tid] = std::move(tm);
            }
        }
        pack.tilesets[ts.id] = std::move(ts);
    }
    return true;
}

bool loadSceneFile(const std::string& path, GamePack& pack, std::string& err) {
    JsonValue j;
    if (!parseJsonFile(path, j, err)) return false;
    SceneDef s;
    s.id = j.getString("id");
    if (s.id.empty()) {
        err = "Scene missing 'id' in " + path;
        return false;
    }
    s.title = j.getString("title", s.id);
    s.music = musicFromString(j.getString("music", "overlook"));
    s.backgroundFile = j.getString("background");
    s.backgroundColor = parseColor(j.get("backgroundColor"), Color{18, 14, 38, 255});

    if (const JsonValue* wb = j.get("walkBounds"); wb && wb->isObject()) {
        s.walkMinX = wb->getInt("minX", 20);
        s.walkMaxX = wb->getInt("maxX", 406);
        s.walkMinY = wb->getInt("minY", 134);
        s.walkMaxY = wb->getInt("maxY", 168);
    }
    s.scaleTop = j.getFloat("scaleTop", 0.90f);
    s.scaleBottom = j.getFloat("scaleBottom", 1.05f);

    if (const JsonValue* wp = j.get("walkPoly"); wp && wp->isArray()) {
        for (const auto& pt : wp->arrVal) {
            if (pt.isArray() && pt.arrVal.size() >= 2) {
                s.walkPoly.push_back(Point{pt.arrVal[0].asFloat(), pt.arrVal[1].asFloat()});
            }
        }
    }
    if (const JsonValue* nav = j.get("navWaypoints"); nav && nav->isArray()) {
        for (const auto& pt : nav->arrVal) {
            if (pt.isArray() && pt.arrVal.size() >= 2) {
                s.navWaypoints.push_back(Point{pt.arrVal[0].asFloat(), pt.arrVal[1].asFloat()});
            }
        }
    }
    if (const JsonValue* wr = j.get("waterRects"); wr && wr->isArray()) {
        for (const auto& r : wr->arrVal) {
            s.waterRects.push_back(parseRect(&r));
        }
    }
    if (const JsonValue* ls = j.get("lights"); ls && ls->isArray()) {
        for (const auto& l : ls->arrVal) {
            LightSource light;
            light.x = l.getFloat("x");
            light.y = l.getFloat("y");
            light.radius = l.getFloat("radius", 36.0f);
            Color c = parseColor(l.get("color"), COL_GOLD);
            light.r = c.r; light.g = c.g; light.b = c.b;
            light.flickerAmp = l.getFloat("flickerAmp", 0.14f);
            light.phase = l.getFloat("phase", 0.0f);
            s.lights.push_back(light);
        }
    }
    if (const JsonValue* pc = j.get("particles"); pc && pc->isObject()) {
        s.particles.count = pc->getInt("count", 16);
        s.particles.rise = pc->getBool("rise", false);
        if (const JsonValue* cols = pc->get("colors"); cols && cols->isArray()) {
            for (const auto& cv : cols->arrVal) {
                s.particles.colors.push_back(parseColor(&cv, COL_GOLD));
            }
        }
        if (const JsonValue* em = pc->get("emitter"); em && em->isObject()) {
            s.particles.hasEmitter = true;
            s.particles.emitterXMin = em->getFloat("xMin", 0.0f);
            s.particles.emitterXMax = em->getFloat("xMax", 0.0f);
            s.particles.emitterY = em->getFloat("y", 0.0f);
            s.particles.emitterChance = em->getFloat("chance", 0.5f);
        }
    }
    if (s.particles.colors.empty()) {
        s.particles.colors.push_back(Color{255, 228, 136, 255});
    }

    // Tile layers (supports flat 1D array OR human-readable 2D row arrays!)
    if (const JsonValue* tl = j.get("tileLayers"); tl && tl->isArray()) {
        for (const auto& layer : tl->arrVal) {
            TileLayerDef def;
            def.name = layer.getString("name");
            def.tilesetId = layer.getString("tileset");
            def.width = layer.getInt("width", 0);
            def.height = layer.getInt("height", 0);
            def.offsetX = layer.getInt("offsetX", 0);
            def.offsetY = layer.getInt("offsetY", 0);
            def.foreground = layer.getBool("foreground", false);
            def.collision = layer.getBool("collision", false);

            if (const JsonValue* rows = layer.get("rows"); rows && rows->isArray()) {
                def.height = static_cast<int>(rows->arrVal.size());
                int maxW = 0;
                for (const auto& row : rows->arrVal) {
                    if (row.isArray() && static_cast<int>(row.arrVal.size()) > maxW) {
                        maxW = static_cast<int>(row.arrVal.size());
                    }
                }
                if (def.width <= 0) def.width = maxW;
                def.data.assign(static_cast<size_t>(def.width * def.height), 0);
                for (int ry = 0; ry < def.height; ++ry) {
                    const auto& row = rows->arrVal[ry];
                    if (!row.isArray()) continue;
                    for (int rx = 0; rx < def.width && rx < static_cast<int>(row.arrVal.size()); ++rx) {
                        def.data[ry * def.width + rx] = row.arrVal[rx].asInt(0);
                    }
                }
            } else if (const JsonValue* data = layer.get("data"); data && data->isArray()) {
                def.data = parseIntList(data);
            }
            s.tileLayers.push_back(std::move(def));
        }
    }

    if (const JsonValue* obs = j.get("obstacles"); obs && obs->isArray()) {
        for (const auto& o : obs->arrVal) {
            SceneObstacleDef od;
            od.box = parseRect(o.get("rect"));
            od.when = parseConditions(o.get("when"));
            s.obstacles.push_back(std::move(od));
        }
    }

    if (const JsonValue* acts = j.get("actors"); acts && acts->isArray()) {
        for (const auto& a : acts->arrVal) {
            SceneActorPlacement p;
            p.actorId = a.getString("actor");
            p.x = a.getFloat("x", 213.0f);
            p.y = a.getFloat("y", 148.0f);
            p.flipH = a.getBool("flipH", false);
            p.drawShadow = a.getBool("shadow", true);
            p.scaleOverride = a.getFloat("scaleOverride", 0.0f);
            p.when = parseConditions(a.get("when"));
            p.isDuelOpponent = a.getBool("isDuelOpponent", false);
            p.duelBaseX = a.getFloat("duelBaseX", p.x);
            p.duelY = a.getFloat("duelY", p.y);
            s.actors.push_back(std::move(p));
        }
    }

    if (const JsonValue* props = j.get("props"); props && props->isArray()) {
        for (const auto& p : props->arrVal) {
            ScenePropDef pd;
            std::string t = p.getString("type", "item_icon");
            if (t == "sprite") pd.type = ScenePropDef::Type::Sprite;
            else if (t == "sparkle_ring") pd.type = ScenePropDef::Type::SparkleRing;
            else if (t == "rect_patch") pd.type = ScenePropDef::Type::RectPatch;
            else pd.type = ScenePropDef::Type::ItemIcon;

            pd.itemId = p.getString("item");
            pd.imageFile = p.getString("image");
            pd.rect = parseRect(p.get("rect"));
            if (const JsonValue* ctr = p.get("center"); ctr && ctr->isArray() && ctr->arrVal.size() >= 2) {
                pd.centerX = ctr->arrVal[0].asFloat();
                pd.centerY = ctr->arrVal[1].asFloat();
            }
            pd.radiusX = p.getFloat("radiusX", 10.0f);
            pd.radiusY = p.getFloat("radiusY", 7.0f);
            pd.count = p.getInt("count", 4);
            pd.speed = p.getFloat("speed", 2.8f);
            pd.color = parseColor(p.get("color"), COL_GOLD);
            pd.when = parseConditions(p.get("when"));
            s.props.push_back(std::move(pd));
        }
    }

    if (const JsonValue* hss = j.get("hotspots"); hss && hss->isArray()) {
        for (const auto& h : hss->arrVal) {
            HotspotDef hs;
            hs.id = h.getString("id");
            hs.name = h.getString("name", hs.id);
            hs.box = parseRect(h.get("box"));
            if (const JsonValue* wt = h.get("walkTo"); wt && wt->isArray() && wt->arrVal.size() >= 2) {
                hs.walkX = wt->arrVal[0].asInt(213);
                hs.walkY = wt->arrVal[1].asInt(148);
            }
            hs.defaultVerb = verbFromString(h.getString("defaultVerb", "look_at"), Verb::LookAt);
            hs.isExit = h.getBool("isExit", false);
            hs.isNpc = h.getBool("isNpc", false);
            hs.faceDir = h.getInt("faceDir", 0);
            hs.visibleWhen = parseConditions(h.get("visibleWhen"));

            if (const JsonValue* ex = h.get("exit"); ex && ex->isObject()) {
                hs.exit.enabled = true;
                hs.isExit = true;
                hs.exit.targetScene = ex->getString("targetScene");
                if (const JsonValue* sp = ex->get("spawn"); sp && sp->isArray() && sp->arrVal.size() >= 2) {
                    hs.exit.spawnX = sp->arrVal[0].asFloat(120.0f);
                    hs.exit.spawnY = sp->arrVal[1].asFloat(152.0f);
                }
                hs.exit.facingLeft = ex->getBool("facingLeft", false);
                hs.exit.lookText = ex->getString("lookText", "A passage to another area.");
            }

            if (const JsonValue* rules = h.get("interactions"); rules && rules->isArray()) {
                for (const auto& r : rules->arrVal) {
                    InteractionRule ir;
                    for (const auto& vs : parseStringList(r.get("verbs"))) {
                        if (vs != "*") ir.verbs.push_back(verbFromString(vs));
                    }
                    ir.items = parseStringList(r.get("items"));
                    ir.when = parseConditions(r.get("when"));
                    ir.actions = parseActions(r.get("actions"));
                    hs.interactions.push_back(std::move(ir));
                }
            }
            s.hotspots.push_back(std::move(hs));
        }
    }

    pack.sceneOrder.push_back(s.id);
    pack.scenes[s.id] = std::move(s);
    return true;
}

bool loadDialogueFile(const std::string& path, GamePack& pack, std::string& err) {
    JsonValue j;
    if (!parseJsonFile(path, j, err)) return false;
    DialogueDef d;
    d.id = j.getString("id");
    if (d.id.empty()) {
        err = "Dialogue missing 'id' in " + path;
        return false;
    }
    d.speakerActor = j.getString("speaker", d.id);
    d.rootNode = j.getString("rootNode", "root");

    if (const JsonValue* os = j.get("onStart"); os && os->isArray()) {
        for (const auto& r : os->arrVal) {
            DialogueStartRule sr;
            sr.when = parseConditions(r.get("when"));
            sr.actions = parseActions(r.get("actions"));
            sr.openNode = r.getString("openNode");
            d.onStart.push_back(std::move(sr));
        }
    }

    if (const JsonValue* nodes = j.get("nodes"); nodes && nodes->isObject()) {
        for (const auto& kv : nodes->objVal) {
            DialogueNodeDef nd;
            nd.id = kv.first;
            const JsonValue* chs = kv.second.isArray() ? &kv.second : kv.second.get("choices");
            if (chs && chs->isArray()) {
                for (const auto& c : chs->arrVal) {
                    DialogueChoiceDef cd;
                    cd.label = c.getString("label");
                    cd.nextNode = c.getString("nextNode");
                    cd.when = parseConditions(c.get("when"));
                    cd.actions = parseActions(c.get("actions"));
                    nd.choices.push_back(std::move(cd));
                }
            }
            d.nodes[nd.id] = std::move(nd);
        }
    }

    pack.dialogues[d.id] = std::move(d);
    return true;
}

bool loadDuelFile(const std::string& path, GamePack& pack, std::string& err) {
    JsonValue j;
    if (!parseJsonFile(path, j, err)) return false;
    DuelConfigDef& d = pack.duel;
    d.enabled = true;
    d.opponentActor = j.getString("opponentActor");
    d.sceneId = j.getString("scene");
    if (const JsonValue* pp = j.get("playerPos"); pp && pp->isArray() && pp->arrVal.size() >= 2) {
        d.playerX = pp->arrVal[0].asFloat(196.0f);
        d.playerY = pp->arrVal[1].asFloat(150.0f);
    }
    if (const JsonValue* op = j.get("opponentPos"); op && op->isArray() && op->arrVal.size() >= 2) {
        d.opponentX = op->arrVal[0].asFloat(256.0f);
        d.opponentY = op->arrVal[1].asFloat(150.0f);
    }
    d.winScore = j.getInt("winScore", 3);
    d.loseScore = j.getInt("loseScore", -2);
    d.music = musicFromString(j.getString("music", "duel"));
    d.returnMusic = musicFromString(j.getString("returnMusic", "pier"));
    d.showSwords = j.getBool("showSwords", true);
    d.fallbackWrongComeback = j.getString("fallbackWrongComeback", d.fallbackWrongComeback);
    d.hitSpeech = parseStringList(j.get("hitSpeech"));
    d.missSpeech = parseStringList(j.get("missSpeech"));
    d.winSpeech = parseStringList(j.get("winSpeech"));
    d.loseSpeech = parseStringList(j.get("loseSpeech"));
    d.onWinActions = parseActions(j.get("onWinActions"));
    d.onLoseActions = parseActions(j.get("onLoseActions"));

    if (const JsonValue* bouts = j.get("bouts"); bouts && bouts->isArray()) {
        for (const auto& b : bouts->arrVal) {
            DuelBoutDef bd;
            bd.insult = b.getString("insult");
            bd.correctComeback = b.getString("correctComeback");
            bd.wrongComebacks = parseStringList(b.get("wrongComebacks"));
            bd.requiresFlag = b.getString("requiresFlag");
            d.bouts.push_back(std::move(bd));
        }
    }
    return true;
}

} // namespace

std::string GamePack::resolvePath(const std::string& rel) const {
    if (rel.empty()) return "";
    return joinPath(rootDir, rel);
}

std::string GamePack::resolveAssetPath(const std::string& rel) const {
    if (rel.empty()) return "";
    std::string direct = joinPath(rootDir, rel);
    if (fileExists(direct)) return direct;
    std::string inAssets = joinPath(joinPath(rootDir, "assets"), rel);
    if (fileExists(inAssets)) return inAssets;
    // Fallback to default romfs root (useful on desktop when testing a custom pack reusing shared assets)
    std::string fallback = joinPath(defaultGameRoot(), rel);
    if (fileExists(fallback)) return fallback;
    return direct;
}

bool loadGamePack(const std::string& rootDir, GamePack& outPack, std::string& errorOut) {
    outPack = GamePack{};
    outPack.rootDir = rootDir;

    std::string manifestPath = outPack.resolvePath("game.json");
    JsonValue j;
    if (!parseJsonFile(manifestPath, j, errorOut)) {
        errorOut = "Failed to load manifest (" + manifestPath + "): " + errorOut;
        return false;
    }

    outPack.id = j.getString("id", "custom_game");
    outPack.windowTitle = j.getString("windowTitle", outPack.id);
    outPack.playerActorId = j.getString("playerActor", "player");
    outPack.startSceneId = j.getString("startScene");
    if (const JsonValue* sp = j.get("startSpawn"); sp && sp->isArray() && sp->arrVal.size() >= 2) {
        outPack.startSpawnX = sp->arrVal[0].asFloat(120.0f);
        outPack.startSpawnY = sp->arrVal[1].asFloat(152.0f);
    }
    outPack.startFacingLeft = j.getBool("startFacingLeft", false);
    outPack.titleMusic = musicFromString(j.getString("titleMusic", "title"));
    outPack.victoryMusic = musicFromString(j.getString("victoryMusic", "victory"));

    // Title screen
    if (const JsonValue* ts = j.get("titleScreen"); ts && ts->isObject()) {
        outPack.titleScreen.backgroundFile = ts->getString("background");
        outPack.titleScreen.waterShimmerYStart = ts->getInt("waterShimmerYStart", 0);
        outPack.titleScreen.waterShimmerYEnd = ts->getInt("waterShimmerYEnd", 0);
        outPack.titleScreen.eyebrow = ts->getString("eyebrow");
        outPack.titleScreen.title = ts->getString("title", outPack.windowTitle);
        outPack.titleScreen.subtitle = ts->getString("subtitle");
        outPack.titleScreen.tagline = ts->getString("tagline");
        outPack.titleScreen.prompt = ts->getString("prompt", outPack.titleScreen.prompt);
        outPack.titleScreen.controlsHint = ts->getString("controlsHint", outPack.titleScreen.controlsHint);
        outPack.titleScreen.onStartActions = parseActions(ts->get("onStartActions"));
    }

    // Ending screen
    if (const JsonValue* es = j.get("endingScreen"); es && es->isObject()) {
        outPack.endingScreen.backgroundFile = es->getString("background");
        outPack.endingScreen.leftPortraitActor = es->getString("leftPortrait");
        outPack.endingScreen.rightPortraitActor = es->getString("rightPortrait");
        outPack.endingScreen.centerSymbol = es->getString("centerSymbol", "<3");
        outPack.endingScreen.title = es->getString("title", "THE END!");
        outPack.endingScreen.body = es->getString("body", "Adventure complete!");
        outPack.endingScreen.prompt = es->getString("prompt", outPack.endingScreen.prompt);
    }

    // UI text & localized verb labels
    if (const JsonValue* ui = j.get("ui"); ui && ui->isObject()) {
        if (const JsonValue* verbs = ui->get("verbs"); verbs && verbs->isObject()) {
            for (size_t i = 0; i < static_cast<size_t>(Verb::Count); ++i) {
                Verb v = static_cast<Verb>(i);
                std::string k = verbKey(v);
                if (verbs->has(k)) outPack.ui.verbLabels[i] = verbs->getString(k);
            }
        }
        outPack.ui.prepGive = ui->getString("prepGive", outPack.ui.prepGive);
        outPack.ui.prepUse = ui->getString("prepUse", outPack.ui.prepUse);
        outPack.ui.progressLabel = ui->getString("progressLabel", outPack.ui.progressLabel);
        outPack.ui.progressFlags = parseStringList(ui->get("progressFlags"));
        outPack.ui.progressTotal = ui->getInt("progressTotal", static_cast<int>(outPack.ui.progressFlags.size()));
        outPack.ui.hintButtonLabel = ui->getString("hintButtonLabel", outPack.ui.hintButtonLabel);
        outPack.ui.hintHoverText = ui->getString("hintHoverText", outPack.ui.hintHoverText);
        outPack.ui.dialoguePrompt = ui->getString("dialoguePrompt", outPack.ui.dialoguePrompt);
        outPack.ui.duelPromptChoose = ui->getString("duelPromptChoose", outPack.ui.duelPromptChoose);
        outPack.ui.duelPromptWait = ui->getString("duelPromptWait", outPack.ui.duelPromptWait);
        outPack.ui.duelContinuePrompt = ui->getString("duelContinuePrompt", outPack.ui.duelContinuePrompt);
        outPack.ui.duelHeader = ui->getString("duelHeader", outPack.ui.duelHeader);
        outPack.ui.pauseTitle = ui->getString("pauseTitle", outPack.ui.pauseTitle);
        outPack.ui.pauseResume = ui->getString("pauseResume", outPack.ui.pauseResume);
        outPack.ui.pauseQuit = ui->getString("pauseQuit", outPack.ui.pauseQuit);
        bool isFrenchUi = (outPack.ui.pauseResume.find("REPRENDRE") != std::string::npos ||
                           outPack.ui.hintButtonLabel.find("AIDE") != std::string::npos);
        outPack.ui.pauseSave = ui->getString("pauseSave", isFrenchUi ? "SAUVEGARDER" : "SAVE");
        outPack.ui.pauseLoad = ui->getString("pauseLoad", isFrenchUi ? "CHARGER" : "LOAD");
        outPack.ui.titleContinue = ui->getString("titleContinue", isFrenchUi ? "CONTINUER" : "CONTINUE");
        outPack.ui.titleNewGame = ui->getString("titleNewGame", isFrenchUi ? "NOUVELLE PARTIE" : "NEW GAME");
        outPack.ui.toastSaved = ui->getString("toastSaved", isFrenchUi ? "Partie sauvegardée !" : "Game saved!");
        outPack.ui.toastLoaded = ui->getString("toastLoaded", isFrenchUi ? "Partie chargée !" : "Game loaded!");
        outPack.ui.toastNoSave = ui->getString("toastNoSave", isFrenchUi ? "Aucune sauvegarde." : "No save file found.");
        outPack.ui.pauseSwitchHeader = ui->getString("pauseSwitchHeader", outPack.ui.pauseSwitchHeader);
        if (ui->has("pauseSwitchLines")) outPack.ui.pauseSwitchLines = parseStringList(ui->get("pauseSwitchLines"));
        outPack.ui.pauseDesktopHeader = ui->getString("pauseDesktopHeader", outPack.ui.pauseDesktopHeader);
        if (ui->has("pauseDesktopLines")) outPack.ui.pauseDesktopLines = parseStringList(ui->get("pauseDesktopLines"));
    }

    // Default fallback responses
    if (const JsonValue* def = j.get("defaults"); def && def->isObject()) {
        outPack.defaults.defaultAction = def->getString("defaultAction", outPack.defaults.defaultAction);
        outPack.defaults.defaultCombine = def->getString("defaultCombine", outPack.defaults.defaultCombine);
        outPack.defaults.defaultExitItem = def->getString("defaultExitItem", outPack.defaults.defaultExitItem);
        outPack.defaults.defaultExitClose = def->getString("defaultExitClose", outPack.defaults.defaultExitClose);
        outPack.defaults.defaultExitPickup = def->getString("defaultExitPickup", outPack.defaults.defaultExitPickup);
        outPack.defaults.defaultExitTalk = def->getString("defaultExitTalk", outPack.defaults.defaultExitTalk);
        outPack.defaults.defaultHint = def->getString("defaultHint", outPack.defaults.defaultHint);
    }

    // Hints
    if (const JsonValue* hints = j.get("hints"); hints && hints->isArray()) {
        for (const auto& h : hints->arrVal) {
            HintRule hr;
            hr.when = parseConditions(h.get("when"));
            hr.speaker = h.getString("speaker", outPack.playerActorId);
            hr.text = h.getString("text");
            outPack.hints.push_back(std::move(hr));
        }
    }

    // Load modular sub-files
    std::string actorsFile = j.getString("actorsFile", "actors.json");
    if (!actorsFile.empty() && fileExists(outPack.resolvePath(actorsFile))) {
        if (!loadActorsFile(outPack.resolvePath(actorsFile), outPack, errorOut)) return false;
    }

    std::string itemsFile = j.getString("itemsFile", "items.json");
    if (!itemsFile.empty() && fileExists(outPack.resolvePath(itemsFile))) {
        if (!loadItemsFile(outPack.resolvePath(itemsFile), outPack, errorOut)) return false;
    }

    std::string tilesetsFile = j.getString("tilesetsFile", "tilesets.json");
    if (!tilesetsFile.empty() && fileExists(outPack.resolvePath(tilesetsFile))) {
        if (!loadTilesetsFile(outPack.resolvePath(tilesetsFile), outPack, errorOut)) return false;
    }

    for (const auto& sf : parseStringList(j.get("scenes"))) {
        if (!loadSceneFile(outPack.resolvePath(sf), outPack, errorOut)) return false;
    }

    for (const auto& df : parseStringList(j.get("dialogues"))) {
        if (!loadDialogueFile(outPack.resolvePath(df), outPack, errorOut)) return false;
    }

    std::string duelFile = j.getString("duelFile");
    if (!duelFile.empty() && fileExists(outPack.resolvePath(duelFile))) {
        if (!loadDuelFile(outPack.resolvePath(duelFile), outPack, errorOut)) return false;
    }

    if (outPack.scenes.empty()) {
        errorOut = "Game pack '" + outPack.id + "' defines no scenes.";
        return false;
    }
    if (outPack.startSceneId.empty() || outPack.scenes.find(outPack.startSceneId) == outPack.scenes.end()) {
        outPack.startSceneId = outPack.sceneOrder.front();
    }

    return true;
}

} // namespace vc
