#include "json.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>

namespace vc {

namespace {

class JsonParser {
public:
    explicit JsonParser(const std::string& s) : src_(s) {}

    bool parse(JsonValue& out, std::string& err) {
        skipWs();
        if (!parseValue(out, err)) return false;
        skipWs();
        if (pos_ != src_.size()) {
            err = "Unexpected trailing characters at byte " + std::to_string(pos_);
            return false;
        }
        return true;
    }

private:
    const std::string& src_;
    size_t pos_ = 0;

    void skipWs() {
        while (pos_ < src_.size()) {
            unsigned char c = static_cast<unsigned char>(src_[pos_]);
            if (c == ' ' || c == '\t' || c == '\r' || c == '\n') {
                ++pos_;
            } else if (c == '/' && pos_ + 1 < src_.size() && src_[pos_ + 1] == '/') {
                // Allow optional // comments in game data JSON files
                pos_ += 2;
                while (pos_ < src_.size() && src_[pos_] != '\n') ++pos_;
            } else {
                break;
            }
        }
    }

    bool parseValue(JsonValue& out, std::string& err) {
        skipWs();
        if (pos_ >= src_.size()) {
            err = "Unexpected end of JSON input";
            return false;
        }
        char c = src_[pos_];
        if (c == '{') return parseObject(out, err);
        if (c == '[') return parseArray(out, err);
        if (c == '"') return parseStringValue(out, err);
        if (c == 't') return parseLiteral("true", JsonValue::Type::Bool, true, out, err);
        if (c == 'f') return parseLiteral("false", JsonValue::Type::Bool, false, out, err);
        if (c == 'n') return parseLiteral("null", JsonValue::Type::Null, false, out, err);
        if (c == '-' || (c >= '0' && c <= '9')) return parseNumber(out, err);

        err = std::string("Unexpected token '") + c + "' at byte " + std::to_string(pos_);
        return false;
    }

    bool parseLiteral(const char* lit, JsonValue::Type t, bool bval, JsonValue& out, std::string& err) {
        size_t len = 0;
        while (lit[len]) ++len;
        if (src_.compare(pos_, len, lit) != 0) {
            err = std::string("Expected '") + lit + "' at byte " + std::to_string(pos_);
            return false;
        }
        pos_ += len;
        out = JsonValue{};
        out.type = t;
        out.boolVal = bval;
        return true;
    }

    static void appendUtf8(std::string& dst, uint32_t cp) {
        if (cp <= 0x7Fu) {
            dst.push_back(static_cast<char>(cp));
        } else if (cp <= 0x7FFu) {
            dst.push_back(static_cast<char>(0xC0u | ((cp >> 6) & 0x1Fu)));
            dst.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        } else if (cp <= 0xFFFFu) {
            dst.push_back(static_cast<char>(0xE0u | ((cp >> 12) & 0x0Fu)));
            dst.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
            dst.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        } else {
            dst.push_back(static_cast<char>(0xF0u | ((cp >> 18) & 0x07u)));
            dst.push_back(static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu)));
            dst.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
            dst.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        }
    }

    bool parseHex4(uint32_t& out) {
        if (pos_ + 4 > src_.size()) return false;
        uint32_t v = 0;
        for (int i = 0; i < 4; ++i) {
            char c = src_[pos_++];
            v <<= 4;
            if (c >= '0' && c <= '9') v |= static_cast<uint32_t>(c - '0');
            else if (c >= 'a' && c <= 'f') v |= static_cast<uint32_t>(10 + c - 'a');
            else if (c >= 'A' && c <= 'F') v |= static_cast<uint32_t>(10 + c - 'A');
            else return false;
        }
        out = v;
        return true;
    }

    bool parseRawString(std::string& out, std::string& err) {
        if (pos_ >= src_.size() || src_[pos_] != '"') {
            err = "Expected '\"' at byte " + std::to_string(pos_);
            return false;
        }
        ++pos_;
        out.clear();
        while (pos_ < src_.size()) {
            char c = src_[pos_++];
            if (c == '"') return true;
            if (c == '\\') {
                if (pos_ >= src_.size()) {
                    err = "Unterminated escape sequence";
                    return false;
                }
                char e = src_[pos_++];
                switch (e) {
                    case '"':  out.push_back('"'); break;
                    case '\\': out.push_back('\\'); break;
                    case '/':  out.push_back('/'); break;
                    case 'b':  out.push_back('\b'); break;
                    case 'f':  out.push_back('\f'); break;
                    case 'n':  out.push_back('\n'); break;
                    case 'r':  out.push_back('\r'); break;
                    case 't':  out.push_back('\t'); break;
                    case 'u': {
                        uint32_t cp = 0;
                        if (!parseHex4(cp)) {
                            err = "Invalid \\uXXXX escape";
                            return false;
                        }
                        if (cp >= 0xD800u && cp <= 0xDBFFu &&
                            pos_ + 2 <= src_.size() && src_[pos_] == '\\' && src_[pos_ + 1] == 'u') {
                            pos_ += 2;
                            uint32_t low = 0;
                            if (!parseHex4(low)) {
                                err = "Invalid UTF-16 surrogate pair";
                                return false;
                            }
                            cp = 0x10000u + (((cp - 0xD800u) << 10) | (low - 0xDC00u));
                        }
                        appendUtf8(out, cp);
                        break;
                    }
                    default:
                        err = std::string("Unknown escape \\") + e;
                        return false;
                }
            } else {
                out.push_back(c);
            }
        }
        err = "Unterminated JSON string";
        return false;
    }

    bool parseStringValue(JsonValue& out, std::string& err) {
        out = JsonValue{};
        out.type = JsonValue::Type::String;
        return parseRawString(out.strVal, err);
    }

    bool parseNumber(JsonValue& out, std::string& err) {
        size_t start = pos_;
        if (src_[pos_] == '-') ++pos_;
        if (pos_ >= src_.size() || !std::isdigit(static_cast<unsigned char>(src_[pos_]))) {
            err = "Invalid number at byte " + std::to_string(start);
            return false;
        }
        if (src_[pos_] == '0') {
            ++pos_;
        } else {
            while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
        }
        if (pos_ < src_.size() && src_[pos_] == '.') {
            ++pos_;
            if (pos_ >= src_.size() || !std::isdigit(static_cast<unsigned char>(src_[pos_]))) {
                err = "Invalid fractional number at byte " + std::to_string(start);
                return false;
            }
            while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
        }
        if (pos_ < src_.size() && (src_[pos_] == 'e' || src_[pos_] == 'E')) {
            ++pos_;
            if (pos_ < src_.size() && (src_[pos_] == '+' || src_[pos_] == '-')) ++pos_;
            if (pos_ >= src_.size() || !std::isdigit(static_cast<unsigned char>(src_[pos_]))) {
                err = "Invalid exponent at byte " + std::to_string(start);
                return false;
            }
            while (pos_ < src_.size() && std::isdigit(static_cast<unsigned char>(src_[pos_]))) ++pos_;
        }
        std::string sub = src_.substr(start, pos_ - start);
        char* endPtr = nullptr;
        double val = std::strtod(sub.c_str(), &endPtr);
        if (!endPtr || *endPtr != '\0') {
            err = "Failed to parse number '" + sub + "'";
            return false;
        }
        out = JsonValue{};
        out.type = JsonValue::Type::Number;
        out.numVal = val;
        return true;
    }

    bool parseArray(JsonValue& out, std::string& err) {
        ++pos_; // skip '['
        out = JsonValue{};
        out.type = JsonValue::Type::Array;
        skipWs();
        if (pos_ < src_.size() && src_[pos_] == ']') {
            ++pos_;
            return true;
        }
        while (pos_ < src_.size()) {
            JsonValue elem;
            if (!parseValue(elem, err)) return false;
            out.arrVal.push_back(std::move(elem));
            skipWs();
            if (pos_ >= src_.size()) break;
            if (src_[pos_] == ']') {
                ++pos_;
                return true;
            }
            if (src_[pos_] == ',') {
                ++pos_;
                skipWs();
                // Allow trailing comma gracefully
                if (pos_ < src_.size() && src_[pos_] == ']') {
                    ++pos_;
                    return true;
                }
                continue;
            }
            err = "Expected ',' or ']' in array at byte " + std::to_string(pos_);
            return false;
        }
        err = "Unterminated array";
        return false;
    }

    bool parseObject(JsonValue& out, std::string& err) {
        ++pos_; // skip '{'
        out = JsonValue{};
        out.type = JsonValue::Type::Object;
        skipWs();
        if (pos_ < src_.size() && src_[pos_] == '}') {
            ++pos_;
            return true;
        }
        while (pos_ < src_.size()) {
            skipWs();
            std::string key;
            if (!parseRawString(key, err)) return false;
            skipWs();
            if (pos_ >= src_.size() || src_[pos_] != ':') {
                err = "Expected ':' after object key '" + key + "' at byte " + std::to_string(pos_);
                return false;
            }
            ++pos_;
            JsonValue val;
            if (!parseValue(val, err)) return false;
            out.objVal[std::move(key)] = std::move(val);
            skipWs();
            if (pos_ >= src_.size()) break;
            if (src_[pos_] == '}') {
                ++pos_;
                return true;
            }
            if (src_[pos_] == ',') {
                ++pos_;
                skipWs();
                if (pos_ < src_.size() && src_[pos_] == '}') {
                    ++pos_;
                    return true;
                }
                continue;
            }
            err = "Expected ',' or '}' in object at byte " + std::to_string(pos_);
            return false;
        }
        err = "Unterminated object";
        return false;
    }
};

} // namespace

bool parseJsonString(const std::string& text, JsonValue& out, std::string& errorOut) {
    JsonParser parser(text);
    return parser.parse(out, errorOut);
}

bool parseJsonFile(const std::string& path, JsonValue& out, std::string& errorOut) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) {
        errorOut = "Could not open file: " + path;
        return false;
    }
    std::fseek(f, 0, SEEK_END);
    long sz = std::ftell(f);
    std::fseek(f, 0, SEEK_SET);
    if (sz < 0) {
        std::fclose(f);
        errorOut = "Could not determine size of file: " + path;
        return false;
    }
    std::string contents(static_cast<size_t>(sz), '\0');
    if (sz > 0) {
        size_t nread = std::fread(&contents[0], 1, static_cast<size_t>(sz), f);
        contents.resize(nread);
    }
    std::fclose(f);
    // Strip UTF-8 BOM if present
    if (contents.size() >= 3 &&
        static_cast<unsigned char>(contents[0]) == 0xEF &&
        static_cast<unsigned char>(contents[1]) == 0xBB &&
        static_cast<unsigned char>(contents[2]) == 0xBF) {
        contents.erase(0, 3);
    }
    return parseJsonString(contents, out, errorOut);
}

} // namespace vc
