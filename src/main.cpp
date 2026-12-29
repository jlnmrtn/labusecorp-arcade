#include "game.hpp"

#include <SDL.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>

#ifdef __SWITCH__
#include <switch.h>
#endif

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#include <emscripten/html5.h>
#endif

namespace {

constexpr int DEFAULT_WIN_W = 1280;
constexpr int DEFAULT_WIN_H = 720;

#ifndef __EMSCRIPTEN__
void saveRendererScreenshot(SDL_Renderer* renderer, const std::string& path) {
    int w = 0, h = 0;
    SDL_GetRendererOutputSize(renderer, &w, &h);
    if (w <= 0 || h <= 0) return;
    SDL_Surface* surf = SDL_CreateRGBSurfaceWithFormat(0, w, h, 32, SDL_PIXELFORMAT_RGBA32);
    if (!surf) return;
    if (SDL_RenderReadPixels(renderer, nullptr, SDL_PIXELFORMAT_RGBA32, surf->pixels, surf->pitch) == 0) {
        SDL_SaveBMP(surf, path.c_str());
        std::fprintf(stderr, "[engine] Saved screenshot: %s (%dx%d)\n", path.c_str(), w, h);
    }
    SDL_FreeSurface(surf);
}
#endif

} // namespace

#ifdef __EMSCRIPTEN__
namespace {

EM_JS(void, vcWebNotifyQuit, (), {
    if (typeof window !== 'undefined' && typeof window.vcOnGameQuit === 'function') {
        window.vcOnGameQuit();
    }
});

EM_JS(void, vcWebNotifyReady, (), {
    if (typeof window !== 'undefined' && typeof window.vcOnEngineReady === 'function') {
        window.vcOnEngineReady();
    }
});

EM_JS(void, vcWebNotifyState, (int mode, int muted, int crt, int hasSave), {
    if (typeof window !== 'undefined' && typeof window.vcOnEngineState === 'function') {
        window.vcOnEngineState(mode, !!muted, !!crt, !!hasSave);
    }
});

struct WebRuntime {
    SDL_Window* window = nullptr;
    SDL_Renderer* renderer = nullptr;
    SDL_GameController* pad = nullptr;
    std::unique_ptr<vc::Game> game;
    bool gameLoaded = false;
    bool inputEnabled = true;
    bool zlPressed = false;
    bool zrPressed = false;
    bool touchActive = false;
    SDL_FingerID activeFingerId = 0;
    float touchStartX = 0.0f;
    float touchStartY = 0.0f;
    Uint64 lastCounter = 0;
    double freq = 1.0;
    int lastNotifiedMode = -99;
    int lastNotifiedMuted = -1;
    int lastNotifiedCrt = -1;
    int lastNotifiedSave = -1;
};

WebRuntime gWeb;

void webPushState(bool force = false) {
    int mode = (gWeb.gameLoaded && gWeb.game) ? static_cast<int>(gWeb.game->mode()) : -1;
    int muted = (gWeb.gameLoaded && gWeb.game && gWeb.game->isMuted()) ? 1 : 0;
    int crt = (gWeb.gameLoaded && gWeb.game && gWeb.game->crtEnabled()) ? 1 : 0;
    int hasSave = (gWeb.gameLoaded && gWeb.game && gWeb.game->hasSaveFile()) ? 1 : 0;
    if (force ||
        mode != gWeb.lastNotifiedMode ||
        muted != gWeb.lastNotifiedMuted ||
        crt != gWeb.lastNotifiedCrt ||
        hasSave != gWeb.lastNotifiedSave) {
        gWeb.lastNotifiedMode = mode;
        gWeb.lastNotifiedMuted = muted;
        gWeb.lastNotifiedCrt = crt;
        gWeb.lastNotifiedSave = hasSave;
        vcWebNotifyState(mode, muted, crt, hasSave);
    }
}

void webFingerToLogical(float fx, float fy, float& vx, float& vy) {
    int ww = 0, wh = 0;
    SDL_GetWindowSize(gWeb.window, &ww, &wh);
    if (ww > 0 && wh > 0) {
        SDL_RenderWindowToLogical(
            gWeb.renderer,
            static_cast<int>(fx * static_cast<float>(ww)),
            static_cast<int>(fy * static_cast<float>(wh)),
            &vx, &vy
        );
    } else {
        vx = fx * vc::VIRTUAL_W;
        vy = fy * vc::VIRTUAL_H;
    }
}

void webMainLoop() {
    Uint64 now = SDL_GetPerformanceCounter();
    float dt = static_cast<float>((now - gWeb.lastCounter) / gWeb.freq);
    gWeb.lastCounter = now;
    if (dt > 0.1f) dt = 0.016f;

    SDL_Event ev;
    while (SDL_PollEvent(&ev)) {
        if (ev.type == SDL_CONTROLLERDEVICEADDED) {
            if (!gWeb.pad && SDL_IsGameController(ev.cdevice.which)) {
                gWeb.pad = SDL_GameControllerOpen(ev.cdevice.which);
            }
            continue;
        }
        if (ev.type == SDL_CONTROLLERDEVICEREMOVED) {
            if (gWeb.pad) {
                SDL_Joystick* joy = SDL_GameControllerGetJoystick(gWeb.pad);
                if (joy && SDL_JoystickInstanceID(joy) == ev.cdevice.which) {
                    SDL_GameControllerClose(gWeb.pad);
                    gWeb.pad = nullptr;
                    gWeb.zlPressed = false;
                    gWeb.zrPressed = false;
                }
            }
            if (!gWeb.pad) {
                for (int i = 0; i < SDL_NumJoysticks(); ++i) {
                    if (SDL_IsGameController(i)) {
                        gWeb.pad = SDL_GameControllerOpen(i);
                        if (gWeb.pad) break;
                    }
                }
            }
            continue;
        }

        if (!gWeb.gameLoaded || !gWeb.game || !gWeb.inputEnabled) {
            continue;
        }

        vc::Game& game = *gWeb.game;
        switch (ev.type) {
            case SDL_MOUSEMOTION:
                if (ev.motion.which != SDL_TOUCH_MOUSEID) {
                    game.moveCursorTo(static_cast<float>(ev.motion.x), static_cast<float>(ev.motion.y));
                }
                break;

            case SDL_MOUSEBUTTONDOWN:
                if (ev.button.which != SDL_TOUCH_MOUSEID) {
                    game.moveCursorTo(static_cast<float>(ev.button.x), static_cast<float>(ev.button.y));
                    if (ev.button.button == SDL_BUTTON_LEFT) {
                        game.onPrimaryAction(true);
                    } else if (ev.button.button == SDL_BUTTON_RIGHT) {
                        game.onSecondaryAction();
                    }
                }
                break;

            case SDL_FINGERDOWN: {
                float vx = 0.0f, vy = 0.0f;
                webFingerToLogical(ev.tfinger.x, ev.tfinger.y, vx, vy);
                gWeb.touchActive = true;
                gWeb.activeFingerId = ev.tfinger.fingerId;
                gWeb.touchStartX = vx;
                gWeb.touchStartY = vy;
                game.moveCursorTo(vx, vy);
                break;
            }
            case SDL_FINGERMOTION: {
                if (!gWeb.touchActive || ev.tfinger.fingerId == gWeb.activeFingerId) {
                    float vx = 0.0f, vy = 0.0f;
                    webFingerToLogical(ev.tfinger.x, ev.tfinger.y, vx, vy);
                    game.moveCursorTo(vx, vy);
                }
                break;
            }
            case SDL_FINGERUP: {
                if (gWeb.touchActive && ev.tfinger.fingerId == gWeb.activeFingerId) {
                    float vx = 0.0f, vy = 0.0f;
                    webFingerToLogical(ev.tfinger.x, ev.tfinger.y, vx, vy);
                    game.moveCursorTo(vx, vy);
                    float dist = std::hypot(vx - gWeb.touchStartX, vy - gWeb.touchStartY);
                    if (dist < 14.0f) {
                        game.onPrimaryAction(true);
                    }
                    gWeb.touchActive = false;
                }
                break;
            }

            case SDL_CONTROLLERBUTTONDOWN:
                switch (ev.cbutton.button) {
                    case SDL_CONTROLLER_BUTTON_A:             game.onPrimaryAction(false); break;
                    case SDL_CONTROLLER_BUTTON_B:             game.onSecondaryAction(); break;
                    case SDL_CONTROLLER_BUTTON_X:             game.onQuickVerb(vc::Verb::LookAt); break;
                    case SDL_CONTROLLER_BUTTON_Y:             game.onQuickVerb(vc::Verb::TalkTo); break;
                    case SDL_CONTROLLER_BUTTON_DPAD_UP:       game.onCycleVerb(-3); break;
                    case SDL_CONTROLLER_BUTTON_DPAD_DOWN:     game.onCycleVerb(3); break;
                    case SDL_CONTROLLER_BUTTON_DPAD_LEFT:
                        if (game.mode() == vc::ScreenMode::Title) game.onTitleMove(-1);
                        else game.onCycleVerb(-1);
                        break;
                    case SDL_CONTROLLER_BUTTON_DPAD_RIGHT:
                        if (game.mode() == vc::ScreenMode::Title) game.onTitleMove(1);
                        else game.onCycleVerb(1);
                        break;
                    case SDL_CONTROLLER_BUTTON_LEFTSHOULDER:  game.onCycleInventory(-1); break;
                    case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: game.onCycleInventory(1); break;
                    case SDL_CONTROLLER_BUTTON_START:         game.onTogglePause(); break;
                    case SDL_CONTROLLER_BUTTON_BACK:          game.onToggleCRT(); break;
                    default: break;
                }
                break;

            case SDL_KEYDOWN:
                switch (ev.key.keysym.sym) {
                    case SDLK_ESCAPE: game.onTogglePause(); break;
                    case SDLK_q:
                        if (game.mode() == vc::ScreenMode::Pause) {
                            game.requestQuit();
                        }
                        break;
                    case SDLK_SPACE:
                    case SDLK_RETURN:
                        if (game.mode() == vc::ScreenMode::Title || game.mode() == vc::ScreenMode::Ending) {
                            game.onPrimaryAction(false);
                        } else if (game.mode() == vc::ScreenMode::Dialogue) {
                            game.onDialogueSelect();
                        } else if (game.mode() == vc::ScreenMode::Duel) {
                            if (game.isDuelAwaitingChoice()) game.onDialogueSelect();
                            else game.onSkipSpeech();
                        } else {
                            game.onSkipSpeech();
                        }
                        break;
                    case SDLK_1: game.onDialogueSelect(0); break;
                    case SDLK_2: game.onDialogueSelect(1); break;
                    case SDLK_3: game.onDialogueSelect(2); break;
                    case SDLK_4: game.onDialogueSelect(3); break;
                    case SDLK_UP:    game.onDialogueMove(-1); break;
                    case SDLK_DOWN:  game.onDialogueMove(1); break;
                    case SDLK_LEFT:  game.onTitleMove(-1); break;
                    case SDLK_RIGHT: game.onTitleMove(1); break;
                    case SDLK_F5:    if (game.mode() == vc::ScreenMode::Playing || game.mode() == vc::ScreenMode::Pause) game.saveGame(false); break;
                    case SDLK_F9:    if (game.mode() == vc::ScreenMode::Playing || game.mode() == vc::ScreenMode::Pause || game.mode() == vc::ScreenMode::Title) game.loadGame(); break;
                    case SDLK_l: game.onQuickVerb(vc::Verb::LookAt); break;
                    case SDLK_t: game.onQuickVerb(vc::Verb::TalkTo); break;
                    case SDLK_p: game.onQuickVerb(vc::Verb::PickUp); break;
                    case SDLK_u: game.onQuickVerb(vc::Verb::Use); break;
                    case SDLK_o: game.onQuickVerb(vc::Verb::Open); break;
                    case SDLK_g: game.onQuickVerb(vc::Verb::Give); break;
                    case SDLK_h: game.onHint(); break;
                    case SDLK_m: game.onToggleMute(); break;
                    case SDLK_F2: game.onToggleCRT(); break;
                    default: break;
                }
                break;

            default:
                break;
        }
    }

    if (gWeb.gameLoaded && gWeb.game && gWeb.inputEnabled && gWeb.pad) {
        vc::Game& game = *gWeb.game;
        auto normAxis = [](Sint16 v) -> float {
            float f = static_cast<float>(v) / 32767.0f;
            if (std::fabs(f) < 0.16f) return 0.0f;
            return (f > 0.0f ? (f - 0.16f) : (f + 0.16f)) / 0.84f;
        };
        float lx = normAxis(SDL_GameControllerGetAxis(gWeb.pad, SDL_CONTROLLER_AXIS_LEFTX));
        float ly = normAxis(SDL_GameControllerGetAxis(gWeb.pad, SDL_CONTROLLER_AXIS_LEFTY));
        float rx = normAxis(SDL_GameControllerGetAxis(gWeb.pad, SDL_CONTROLLER_AXIS_RIGHTX));
        float ry = normAxis(SDL_GameControllerGetAxis(gWeb.pad, SDL_CONTROLLER_AXIS_RIGHTY));

        float dx = (lx * 185.0f + rx * 85.0f) * dt;
        float dy = (ly * 185.0f + ry * 85.0f) * dt;
        if (std::fabs(dx) > 0.01f || std::fabs(dy) > 0.01f) {
            game.moveCursorBy(dx, dy);
        }

        Sint16 zl = SDL_GameControllerGetAxis(gWeb.pad, SDL_CONTROLLER_AXIS_TRIGGERLEFT);
        Sint16 zr = SDL_GameControllerGetAxis(gWeb.pad, SDL_CONTROLLER_AXIS_TRIGGERRIGHT);
        if (zl > 16000 && !gWeb.zlPressed) { gWeb.zlPressed = true; game.onToggleCRT(); }
        else if (zl < 8000) { gWeb.zlPressed = false; }
        if (zr > 16000 && !gWeb.zrPressed) { gWeb.zrPressed = true; game.onToggleMute(); }
        else if (zr < 8000) { gWeb.zrPressed = false; }
    }

    SDL_SetRenderDrawColor(gWeb.renderer, 8, 4, 16, 255);
    SDL_RenderClear(gWeb.renderer);

    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->update(dt);
        if (gWeb.game->shouldQuit()) {
            gWeb.game->shutdown();
            gWeb.game.reset();
            gWeb.gameLoaded = false;
            webPushState(true);
            vcWebNotifyQuit();
        } else {
            gWeb.game->render(gWeb.renderer);
            webPushState(false);
        }
    }

    SDL_RenderPresent(gWeb.renderer);
}

} // namespace

extern "C" {

EMSCRIPTEN_KEEPALIVE
int web_load_game(const char* gameDir) {
    if (!gWeb.renderer || !gameDir) return 0;
    if (gWeb.game) {
        gWeb.game->shutdown();
        gWeb.game.reset();
        gWeb.gameLoaded = false;
    }
    auto next = std::make_unique<vc::Game>();
    if (!next->init(gWeb.renderer, std::string(gameDir))) {
        std::fprintf(stderr, "[web] Failed to load game from %s\n", gameDir);
        webPushState(true);
        return 0;
    }
    gWeb.game = std::move(next);
    gWeb.gameLoaded = true;
    gWeb.inputEnabled = true;
    gWeb.touchActive = false;
    gWeb.lastCounter = SDL_GetPerformanceCounter();
    SDL_SetWindowTitle(gWeb.window, gWeb.game->pack().windowTitle.c_str());
    webPushState(true);
    return 1;
}

EMSCRIPTEN_KEEPALIVE
void web_unload_game() {
    if (gWeb.game) {
        gWeb.game->shutdown();
        gWeb.game.reset();
    }
    gWeb.gameLoaded = false;
    gWeb.touchActive = false;
    webPushState(true);
}

EMSCRIPTEN_KEEPALIVE
void web_toggle_mute() {
    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->onToggleMute();
        webPushState(true);
    }
}

EMSCRIPTEN_KEEPALIVE
int web_is_muted() {
    return (gWeb.gameLoaded && gWeb.game && gWeb.game->isMuted()) ? 1 : 0;
}

EMSCRIPTEN_KEEPALIVE
void web_toggle_crt() {
    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->onToggleCRT();
        webPushState(true);
    }
}

EMSCRIPTEN_KEEPALIVE
int web_is_crt() {
    return (gWeb.gameLoaded && gWeb.game && gWeb.game->crtEnabled()) ? 1 : 0;
}

EMSCRIPTEN_KEEPALIVE
void web_toggle_pause() {
    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->onTogglePause();
        webPushState(true);
    }
}

EMSCRIPTEN_KEEPALIVE
void web_trigger_hint() {
    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->onHint();
    }
}

EMSCRIPTEN_KEEPALIVE
int web_save_game() {
    if (!gWeb.gameLoaded || !gWeb.game) return 0;
    auto m = gWeb.game->mode();
    if (m != vc::ScreenMode::Playing && m != vc::ScreenMode::Pause) return 0;
    bool ok = gWeb.game->saveGame(false);
    webPushState(true);
    return ok ? 1 : 0;
}

EMSCRIPTEN_KEEPALIVE
int web_load_save() {
    if (!gWeb.gameLoaded || !gWeb.game) return 0;
    auto m = gWeb.game->mode();
    if (m != vc::ScreenMode::Playing && m != vc::ScreenMode::Pause && m != vc::ScreenMode::Title) return 0;
    bool ok = gWeb.game->loadGame();
    webPushState(true);
    return ok ? 1 : 0;
}

EMSCRIPTEN_KEEPALIVE
int web_has_save() {
    return (gWeb.gameLoaded && gWeb.game && gWeb.game->hasSaveFile()) ? 1 : 0;
}

EMSCRIPTEN_KEEPALIVE
void web_refresh_save_status() {
    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->reloadSaveStatus();
        webPushState(true);
    }
}

EMSCRIPTEN_KEEPALIVE
void web_quick_verb(int verbIdx) {
    if (!gWeb.gameLoaded || !gWeb.game) return;
    if (verbIdx < 0 || verbIdx >= static_cast<int>(vc::Verb::Count)) return;
    gWeb.game->onQuickVerb(static_cast<vc::Verb>(verbIdx));
}

EMSCRIPTEN_KEEPALIVE
void web_secondary_action() {
    if (gWeb.gameLoaded && gWeb.game) {
        gWeb.game->onSecondaryAction();
    }
}

EMSCRIPTEN_KEEPALIVE
void web_skip_speech() {
    if (!gWeb.gameLoaded || !gWeb.game) return;
    auto m = gWeb.game->mode();
    if (m == vc::ScreenMode::Title || m == vc::ScreenMode::Ending) {
        gWeb.game->onPrimaryAction(false);
    } else if (m == vc::ScreenMode::Dialogue) {
        gWeb.game->onDialogueSelect();
    } else if (m == vc::ScreenMode::Duel) {
        if (gWeb.game->isDuelAwaitingChoice()) gWeb.game->onDialogueSelect();
        else gWeb.game->onSkipSpeech();
    } else {
        gWeb.game->onSkipSpeech();
    }
}

EMSCRIPTEN_KEEPALIVE
void web_set_input_enabled(int enabled) {
    gWeb.inputEnabled = (enabled != 0);
}

EMSCRIPTEN_KEEPALIVE
int web_get_mode() {
    return (gWeb.gameLoaded && gWeb.game) ? static_cast<int>(gWeb.game->mode()) : -1;
}

} // extern "C"

int main(int, char**) {
    SDL_SetHint(SDL_HINT_EMSCRIPTEN_KEYBOARD_ELEMENT, "#canvas");
    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "0");

    Uint32 sdlFlags = SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK;
    if (SDL_Init(sdlFlags) != 0) {
        std::fprintf(stderr, "[web] SDL_Init failed: %s\n", SDL_GetError());
        return 1;
    }

    gWeb.window = SDL_CreateWindow(
        "Velvet Engine",
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        DEFAULT_WIN_W, DEFAULT_WIN_H,
        SDL_WINDOW_SHOWN
    );
    if (!gWeb.window) {
        std::fprintf(stderr, "[web] SDL_CreateWindow failed: %s\n", SDL_GetError());
        return 1;
    }

    gWeb.renderer = SDL_CreateRenderer(
        gWeb.window, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC
    );
    if (!gWeb.renderer) {
        gWeb.renderer = SDL_CreateRenderer(gWeb.window, -1, SDL_RENDERER_SOFTWARE);
    }
    if (!gWeb.renderer) {
        std::fprintf(stderr, "[web] SDL_CreateRenderer failed: %s\n", SDL_GetError());
        return 1;
    }

    SDL_RenderSetLogicalSize(gWeb.renderer, vc::VIRTUAL_W, vc::VIRTUAL_H);
    SDL_ShowCursor(SDL_DISABLE);

    for (int i = 0; i < SDL_NumJoysticks(); ++i) {
        if (SDL_IsGameController(i)) {
            gWeb.pad = SDL_GameControllerOpen(i);
            if (gWeb.pad) break;
        }
    }

    gWeb.lastCounter = SDL_GetPerformanceCounter();
    gWeb.freq = static_cast<double>(SDL_GetPerformanceFrequency());

    emscripten_set_main_loop(webMainLoop, 0, 0);
    vcWebNotifyReady();
    return 0;
}

#else

int main(int argc, char** argv) {
#ifdef __SWITCH__
    romfsInit();
#endif

    // CLI options: --game <dir>, --capture [dir], --qa-test
    bool captureMode = false;
    bool qaTestMode = false;
    std::string captureDir = "captures";
    std::string gameDir;
    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--capture") == 0) {
            captureMode = true;
            if (i + 1 < argc && argv[i + 1][0] != '-') captureDir = argv[++i];
        } else if (std::strcmp(argv[i], "--qa-test") == 0) {
            qaTestMode = true;
        } else if (std::strcmp(argv[i], "--game") == 0 && i + 1 < argc) {
            gameDir = argv[++i];
        }
    }

#ifdef __SWITCH__
    SDL_SetHint(SDL_HINT_GAMECONTROLLER_USE_BUTTON_LABELS, "1");
#endif

    Uint32 sdlFlags = SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER | SDL_INIT_JOYSTICK;
    if (SDL_Init(sdlFlags) != 0) {
        std::fprintf(stderr, "SDL_Init failed: %s\n", SDL_GetError());
#ifdef __SWITCH__
        romfsExit();
#endif
        return 1;
    }

    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "0"); // Crisp nearest-neighbor VGA pixels

#ifdef __SWITCH__
    Uint32 winFlags = SDL_WINDOW_FULLSCREEN;
#else
    Uint32 winFlags = SDL_WINDOW_RESIZABLE | SDL_WINDOW_SHOWN;
#endif

    SDL_Window* window = SDL_CreateWindow(
        "Velvet Engine",
        SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED,
        DEFAULT_WIN_W, DEFAULT_WIN_H,
        winFlags
    );
    if (!window) {
        std::fprintf(stderr, "SDL_CreateWindow failed: %s\n", SDL_GetError());
        SDL_Quit();
#ifdef __SWITCH__
        romfsExit();
#endif
        return 1;
    }

    SDL_Renderer* renderer = SDL_CreateRenderer(
        window, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC
    );
    if (!renderer) {
        renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_SOFTWARE);
    }
    if (!renderer) {
        std::fprintf(stderr, "SDL_CreateRenderer failed: %s\n", SDL_GetError());
        SDL_DestroyWindow(window);
        SDL_Quit();
#ifdef __SWITCH__
        romfsExit();
#endif
        return 1;
    }

    SDL_RenderSetLogicalSize(renderer, vc::VIRTUAL_W, vc::VIRTUAL_H);
    SDL_ShowCursor(SDL_DISABLE);

    SDL_GameController* pad = nullptr;
    for (int i = 0; i < SDL_NumJoysticks(); ++i) {
        if (SDL_IsGameController(i)) {
            pad = SDL_GameControllerOpen(i);
            if (pad) break;
        }
    }

    vc::Game game;
    if (!game.init(renderer, gameDir)) {
        std::fprintf(stderr, "Failed to initialize game pack.\n");
        if (pad) SDL_GameControllerClose(pad);
        SDL_DestroyRenderer(renderer);
        SDL_DestroyWindow(window);
        SDL_Quit();
#ifdef __SWITCH__
        romfsExit();
#endif
        return 1;
    }

    SDL_SetWindowTitle(window, game.pack().windowTitle.c_str());

    if (qaTestMode) {
        bool ok = game.runAutomatedQaTests();
        game.shutdown();
        if (pad) SDL_GameControllerClose(pad);
        SDL_DestroyRenderer(renderer);
        SDL_DestroyWindow(window);
        SDL_Quit();
#ifdef __SWITCH__
        romfsExit();
#endif
        return ok ? 0 : 1;
    }

    if (captureMode) {
        auto stepSec = [&](float sec) {
            int steps = static_cast<int>(sec * 60.0f);
            for (int k = 0; k < steps; ++k) {
                game.update(1.0f / 60.0f);
            }
        };
        auto snap = [&](const std::string& name, float advanceSec) {
            SDL_PumpEvents();
            stepSec(advanceSec);
            SDL_SetRenderDrawColor(renderer, 8, 4, 16, 255);
            SDL_RenderClear(renderer);
            game.render(renderer);
            saveRendererScreenshot(renderer, captureDir + "/" + name + ".bmp");
            SDL_RenderPresent(renderer);
        };

        snap("01_title", 0.5f);
        game.onPrimaryAction(false);

        int idx = 2;
        for (const auto& sid : game.pack().sceneOrder) {
            const auto& sc = game.pack().scenes.at(sid);
            for (int s = 0; s < 4; ++s) game.onSkipSpeech();
            game.enterScene(sid,
                            static_cast<float>((sc.walkMinX + sc.walkMaxX) / 2),
                            static_cast<float>((sc.walkMinY + sc.walkMaxY) / 2),
                            true);
            char buf[64];
            std::snprintf(buf, sizeof(buf), "%02d_%s", idx++, sid.c_str());
            snap(buf, 0.4f);
        }

        if (game.pack().duel.enabled) {
            game.debugStartDuelForCapture();
            char buf[64];
            std::snprintf(buf, sizeof(buf), "%02d_duel", idx++);
            snap(buf, 0.3f);
        }

        game.debugTriggerEndingForCapture();
        char buf[64];
        std::snprintf(buf, sizeof(buf), "%02d_ending", idx++);
        snap(buf, 0.4f);

        game.shutdown();
        if (pad) SDL_GameControllerClose(pad);
        SDL_DestroyRenderer(renderer);
        SDL_DestroyWindow(window);
        SDL_Quit();
#ifdef __SWITCH__
        romfsExit();
#endif
        return 0;
    }

    bool running = true;
    bool zlPressed = false;
    bool zrPressed = false;
    bool touchActive = false;
    SDL_FingerID activeFingerId = 0;
    float touchStartX = 0.0f;
    float touchStartY = 0.0f;

    auto fingerToLogical = [&](float fx, float fy, float& vx, float& vy) {
        int ww = 0, wh = 0;
        SDL_GetWindowSize(window, &ww, &wh);
        if (ww > 0 && wh > 0) {
            SDL_RenderWindowToLogical(
                renderer,
                static_cast<int>(fx * static_cast<float>(ww)),
                static_cast<int>(fy * static_cast<float>(wh)),
                &vx, &vy
            );
        } else {
            vx = fx * vc::VIRTUAL_W;
            vy = fy * vc::VIRTUAL_H;
        }
    };

    Uint64 lastCounter = SDL_GetPerformanceCounter();
    double freq = static_cast<double>(SDL_GetPerformanceFrequency());

#ifdef __SWITCH__
    while (running && appletMainLoop()) {
#else
    while (running) {
#endif
        Uint64 now = SDL_GetPerformanceCounter();
        float dt = static_cast<float>((now - lastCounter) / freq);
        lastCounter = now;
        if (dt > 0.1f) dt = 0.016f;

        SDL_Event ev;
        while (SDL_PollEvent(&ev)) {
            switch (ev.type) {
                case SDL_QUIT:
                    running = false;
                    break;

                case SDL_MOUSEMOTION:
                    game.moveCursorTo(static_cast<float>(ev.motion.x), static_cast<float>(ev.motion.y));
                    break;

                case SDL_MOUSEBUTTONDOWN:
                    game.moveCursorTo(static_cast<float>(ev.button.x), static_cast<float>(ev.button.y));
                    if (ev.button.button == SDL_BUTTON_LEFT) {
                        game.onPrimaryAction(true);
                    } else if (ev.button.button == SDL_BUTTON_RIGHT) {
                        game.onSecondaryAction();
                    }
                    break;

                case SDL_FINGERDOWN: {
                    float vx = 0.0f, vy = 0.0f;
                    fingerToLogical(ev.tfinger.x, ev.tfinger.y, vx, vy);
                    touchActive = true;
                    activeFingerId = ev.tfinger.fingerId;
                    touchStartX = vx;
                    touchStartY = vy;
                    game.moveCursorTo(vx, vy);
                    break;
                }
                case SDL_FINGERMOTION: {
                    if (!touchActive || ev.tfinger.fingerId == activeFingerId) {
                        float vx = 0.0f, vy = 0.0f;
                        fingerToLogical(ev.tfinger.x, ev.tfinger.y, vx, vy);
                        game.moveCursorTo(vx, vy);
                    }
                    break;
                }
                case SDL_FINGERUP: {
                    if (touchActive && ev.tfinger.fingerId == activeFingerId) {
                        float vx = 0.0f, vy = 0.0f;
                        fingerToLogical(ev.tfinger.x, ev.tfinger.y, vx, vy);
                        game.moveCursorTo(vx, vy);
                        float dist = std::hypot(vx - touchStartX, vy - touchStartY);
                        if (dist < 10.0f) {
                            game.onPrimaryAction(true);
                        }
                        touchActive = false;
                    }
                    break;
                }

                case SDL_CONTROLLERDEVICEADDED:
                    if (!pad && SDL_IsGameController(ev.cdevice.which)) {
                        pad = SDL_GameControllerOpen(ev.cdevice.which);
                    }
                    break;

                case SDL_CONTROLLERDEVICEREMOVED:
                    if (pad) {
                        SDL_Joystick* joy = SDL_GameControllerGetJoystick(pad);
                        if (joy && SDL_JoystickInstanceID(joy) == ev.cdevice.which) {
                            SDL_GameControllerClose(pad);
                            pad = nullptr;
                            zlPressed = false;
                            zrPressed = false;
                        }
                    }
                    if (!pad) {
                        for (int i = 0; i < SDL_NumJoysticks(); ++i) {
                            if (SDL_IsGameController(i)) {
                                pad = SDL_GameControllerOpen(i);
                                if (pad) break;
                            }
                        }
                    }
                    break;

                case SDL_CONTROLLERBUTTONDOWN:
                    switch (ev.cbutton.button) {
                        case SDL_CONTROLLER_BUTTON_A:             game.onPrimaryAction(false); break;
                        case SDL_CONTROLLER_BUTTON_B:             game.onSecondaryAction(); break;
                        case SDL_CONTROLLER_BUTTON_X:             game.onQuickVerb(vc::Verb::LookAt); break;
                        case SDL_CONTROLLER_BUTTON_Y:             game.onQuickVerb(vc::Verb::TalkTo); break;
                        case SDL_CONTROLLER_BUTTON_DPAD_UP:       game.onCycleVerb(-3); break;
                        case SDL_CONTROLLER_BUTTON_DPAD_DOWN:     game.onCycleVerb(3); break;
                        case SDL_CONTROLLER_BUTTON_DPAD_LEFT:
                            if (game.mode() == vc::ScreenMode::Title) game.onTitleMove(-1);
                            else game.onCycleVerb(-1);
                            break;
                        case SDL_CONTROLLER_BUTTON_DPAD_RIGHT:
                            if (game.mode() == vc::ScreenMode::Title) game.onTitleMove(1);
                            else game.onCycleVerb(1);
                            break;
                        case SDL_CONTROLLER_BUTTON_LEFTSHOULDER:  game.onCycleInventory(-1); break;
                        case SDL_CONTROLLER_BUTTON_RIGHTSHOULDER: game.onCycleInventory(1); break;
                        case SDL_CONTROLLER_BUTTON_START:         game.onTogglePause(); break;
                        case SDL_CONTROLLER_BUTTON_BACK:          game.onToggleCRT(); break;
                        default: break;
                    }
                    break;

                case SDL_KEYDOWN:
                    switch (ev.key.keysym.sym) {
                        case SDLK_ESCAPE: game.onTogglePause(); break;
                        case SDLK_q:
                            if (game.mode() == vc::ScreenMode::Pause) {
                                game.requestQuit();
                                running = false;
                            }
                            break;
                        case SDLK_SPACE:
                        case SDLK_RETURN:
                            if (game.mode() == vc::ScreenMode::Title || game.mode() == vc::ScreenMode::Ending) {
                                game.onPrimaryAction(false);
                            } else if (game.mode() == vc::ScreenMode::Dialogue) {
                                game.onDialogueSelect();
                            } else if (game.mode() == vc::ScreenMode::Duel) {
                                if (game.isDuelAwaitingChoice()) game.onDialogueSelect();
                                else game.onSkipSpeech();
                            } else {
                                game.onSkipSpeech();
                            }
                            break;
                        case SDLK_1: game.onDialogueSelect(0); break;
                        case SDLK_2: game.onDialogueSelect(1); break;
                        case SDLK_3: game.onDialogueSelect(2); break;
                        case SDLK_4: game.onDialogueSelect(3); break;
                        case SDLK_UP:    game.onDialogueMove(-1); break;
                        case SDLK_DOWN:  game.onDialogueMove(1); break;
                        case SDLK_LEFT:  game.onTitleMove(-1); break;
                        case SDLK_RIGHT: game.onTitleMove(1); break;
                        case SDLK_F5:    if (game.mode() == vc::ScreenMode::Playing || game.mode() == vc::ScreenMode::Pause) game.saveGame(false); break;
                        case SDLK_F9:    if (game.mode() == vc::ScreenMode::Playing || game.mode() == vc::ScreenMode::Pause || game.mode() == vc::ScreenMode::Title) game.loadGame(); break;
                        case SDLK_l: game.onQuickVerb(vc::Verb::LookAt); break;
                        case SDLK_t: game.onQuickVerb(vc::Verb::TalkTo); break;
                        case SDLK_p: game.onQuickVerb(vc::Verb::PickUp); break;
                        case SDLK_u: game.onQuickVerb(vc::Verb::Use); break;
                        case SDLK_o: game.onQuickVerb(vc::Verb::Open); break;
                        case SDLK_g: game.onQuickVerb(vc::Verb::Give); break;
                        case SDLK_h: game.onHint(); break;
                        case SDLK_m: game.onToggleMute(); break;
                        case SDLK_F2: game.onToggleCRT(); break;
                        case SDLK_F12: saveRendererScreenshot(renderer, "screenshot.bmp"); break;
                        default: break;
                    }
                    break;

                default:
                    break;
            }
        }

        if (pad) {
            auto normAxis = [](Sint16 v) -> float {
                float f = static_cast<float>(v) / 32767.0f;
                if (std::fabs(f) < 0.16f) return 0.0f;
                return (f > 0.0f ? (f - 0.16f) : (f + 0.16f)) / 0.84f;
            };
            float lx = normAxis(SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_LEFTX));
            float ly = normAxis(SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_LEFTY));
            float rx = normAxis(SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_RIGHTX));
            float ry = normAxis(SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_RIGHTY));

            float dx = (lx * 185.0f + rx * 85.0f) * dt;
            float dy = (ly * 185.0f + ry * 85.0f) * dt;
            if (std::fabs(dx) > 0.01f || std::fabs(dy) > 0.01f) {
                game.moveCursorBy(dx, dy);
            }

            Sint16 zl = SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERLEFT);
            Sint16 zr = SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERRIGHT);
            if (zl > 16000 && !zlPressed) { zlPressed = true; game.onToggleCRT(); }
            else if (zl < 8000) { zlPressed = false; }
            if (zr > 16000 && !zrPressed) { zrPressed = true; game.onToggleMute(); }
            else if (zr < 8000) { zrPressed = false; }
        }

        game.update(dt);
        if (game.shouldQuit()) {
            running = false;
            break;
        }

        SDL_SetRenderDrawColor(renderer, 8, 4, 16, 255);
        SDL_RenderClear(renderer);
        game.render(renderer);
        SDL_RenderPresent(renderer);
    }

    game.shutdown();
    if (pad) SDL_GameControllerClose(pad);
    SDL_DestroyRenderer(renderer);
    SDL_DestroyWindow(window);
    SDL_Quit();

#ifdef __SWITCH__
    romfsExit();
#endif
    return 0;
}

#endif // __EMSCRIPTEN__
