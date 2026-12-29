#pragma once

#include "types.hpp"
#include <SDL.h>
#include <atomic>
#include <cstdint>

namespace vc {

class AudioEngine {
public:
    AudioEngine();
    bool init();
    void shutdown();

    void setTrack(MusicTrack track);
    void playSfx(SfxId sfx);
    void setMuted(bool m);
    bool isMuted() const { return muted_.load(); }
    void toggleMute() { setMuted(!isMuted()); }

    // Offline render helper (also used by audioCallback)
    void mix(int16_t* out, int frames);

private:
    static void audioCallback(void* userdata, Uint8* stream, int len);

    SDL_AudioDeviceID dev_ = 0;
    std::atomic<bool> muted_{false};
    std::atomic<int> currentTrack_{0};

    // Music sequencer state (accessed on audio thread)
    double sampleRate_ = 44100.0;
    double stepAccum_ = 0.0;
    int stepIndex_ = 0;
    int activeTrack_ = -1;
    int pendingTrack_ = -1;
    double fadeGain_ = 1.0;
    int fadeDir_ = 0; // -1 = fading out before switch, +1 = fading in, 0 = steady

    enum class InstType : int {
        SteelPan = 0,
        PanFlute = 1,
        Accordion = 2,
        Marimba = 3,
        Bass = 4,
        Skank = 5,
        Rhodes = 6,
        NoirBrass = 7,
        SynthLead = 8,
        MoogBass = 9,
        GlassBell = 10,
        PercKick = 11,
        PercClave = 12,
        PercShaker = 13,
        PercCongaLo = 14,
        PercCongaHi = 15,
        PercCowbell = 16,
        PercBrushSnare = 17
    };

    struct Voice {
        double phase = 0.0;
        double phase2 = 0.0;
        double lfoPhase = 0.0;
        double freq = 0.0;
        double env = 0.0;
        double targetEnv = 0.0;
        double attackRate = 0.01;
        double decay = 0.9998;
        double modIdx = 0.0;
        double lpState = 0.0;
        double lpCoeff = 0.35;
        double panL = 0.5;
        double panR = 0.5;
        double reverbSend = 0.25;
        bool inAttack = false;
        InstType type = InstType::SteelPan;
    };

    // 0: SteelPan lead
    // 1: Counter-melody (PanFlute / Accordion / Marimba)
    // 2: Warm Reggae/Calypso Bass
    // 3..6: 4-note Skank / Island Chord Ensemble
    // 7: Kick slot, 8: Conga slot, 9: Clave/Cowbell slot, 10: Shaker slot
    // 11: Sparkling Marimba/Kalimba Arp & Fill voice
    static constexpr int NUM_VOICES = 12;
    Voice voices_[NUM_VOICES];
    uint32_t rng_ = 0x1337BEEF;

    // Warm Stereo Caribbean Dub Delay + Room Diffusion (~260 KB total, zero heap alloc)
    static constexpr int DELAY_SIZE = 32768; // power-of-2 ring buffer (~0.74s @ 44.1kHz)
    static constexpr int DELAY_MASK = DELAY_SIZE - 1;
    float delayL_[DELAY_SIZE] = {};
    float delayR_[DELAY_SIZE] = {};
    int delayPos_ = 0;
    double delayLpL_ = 0.0;
    double delayLpR_ = 0.0;

    // Subtle master warmth DC-block / soft-filter state
    double masterLpL_ = 0.0;
    double masterLpR_ = 0.0;

    struct SfxSlot {
        bool active = false;
        SfxId id = SfxId::Click;
        double time = 0.0;
        double duration = 0.1;
        double phase = 0.0;
        double phase2 = 0.0;
    };
    static constexpr int MAX_SFX = 8;
    SfxSlot sfxSlots_[MAX_SFX];
};

} // namespace vc
