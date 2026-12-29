#include "vimg.hpp"

#include <cstdio>
#include <cstring>

namespace vc {

static uint16_t readU16LE(const uint8_t* p) {
    return static_cast<uint16_t>(p[0]) | (static_cast<uint16_t>(p[1]) << 8);
}

bool VImage::loadFromFile(const std::string& path, SDL_Renderer* renderer) {
    destroy();

    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) {
        std::fprintf(stderr, "[vimg] Failed to open %s\n", path.c_str());
        return false;
    }

    std::fseek(f, 0, SEEK_END);
    long sz = std::ftell(f);
    std::fseek(f, 0, SEEK_SET);
    if (sz < 9) {
        std::fclose(f);
        return false;
    }

    std::vector<uint8_t> buf(static_cast<size_t>(sz));
    if (std::fread(buf.data(), 1, buf.size(), f) != buf.size()) {
        std::fclose(f);
        return false;
    }
    std::fclose(f);

    if (std::memcmp(buf.data(), "VIMG", 4) != 0) {
        std::fprintf(stderr, "[vimg] Invalid magic in %s\n", path.c_str());
        return false;
    }

    width  = readU16LE(buf.data() + 4);
    height = readU16LE(buf.data() + 6);
    uint8_t flags = buf[8];

    size_t totalPixels = static_cast<size_t>(width) * static_cast<size_t>(height);
    pixels.assign(totalPixels, 0);

    size_t off = 9;
    if (flags == 2) {
        // VIMG opaque RGB24 (3 bytes/pixel — fast & compact for full-color HD 720p backgrounds)
        size_t dst = 0;
        while (off + 3 <= buf.size() && dst < totalPixels) {
            uint8_t r = buf[off++];
            uint8_t g = buf[off++];
            uint8_t b = buf[off++];
            pixels[dst++] = static_cast<uint32_t>(r)
                          | (static_cast<uint32_t>(g) << 8)
                          | (static_cast<uint32_t>(b) << 16)
                          | (0xFFu << 24);
        }
    } else if (flags & 1) {
        size_t dst = 0;
        while (off + 5 <= buf.size() && dst < totalPixels) {
            uint8_t count = buf[off++];
            uint8_t r = buf[off++];
            uint8_t g = buf[off++];
            uint8_t b = buf[off++];
            uint8_t a = buf[off++];
            uint32_t px = static_cast<uint32_t>(r)
                        | (static_cast<uint32_t>(g) << 8)
                        | (static_cast<uint32_t>(b) << 16)
                        | (static_cast<uint32_t>(a) << 24);
            for (int i = 0; i < count && dst < totalPixels; ++i) {
                pixels[dst++] = px;
            }
        }
    } else {
        size_t dst = 0;
        while (off + 4 <= buf.size() && dst < totalPixels) {
            uint8_t r = buf[off++];
            uint8_t g = buf[off++];
            uint8_t b = buf[off++];
            uint8_t a = buf[off++];
            pixels[dst++] = static_cast<uint32_t>(r)
                          | (static_cast<uint32_t>(g) << 8)
                          | (static_cast<uint32_t>(b) << 16)
                          | (static_cast<uint32_t>(a) << 24);
        }
    }

    if (renderer) {
        texture = SDL_CreateTexture(
            renderer,
            SDL_PIXELFORMAT_ABGR8888,
            SDL_TEXTUREACCESS_STATIC,
            width,
            height
        );
        if (texture) {
            SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND);
#if SDL_VERSION_ATLEAST(2, 0, 12)
            if (width >= 120 || height >= 120) {
                SDL_SetTextureScaleMode(texture, SDL_ScaleModeLinear);
            }
#endif
            SDL_UpdateTexture(texture, nullptr, pixels.data(), width * 4);
            pixels.clear();
            pixels.shrink_to_fit();
        }
    }
    return true;
}

void VImage::destroy() {
    if (texture) {
        SDL_DestroyTexture(texture);
        texture = nullptr;
    }
    pixels.clear();
    width = 0;
    height = 0;
}

} // namespace vc
