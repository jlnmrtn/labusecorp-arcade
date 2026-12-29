#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace vc {

// Minimal, zero-dependency JSON DOM parser compatible with -fno-rtti -fno-exceptions
// (works identically on Nintendo Switch libnx and desktop macOS/Linux).
struct JsonValue {
    enum class Type {
        Null,
        Bool,
        Number,
        String,
        Array,
        Object
    };

    Type type = Type::Null;
    bool boolVal = false;
    double numVal = 0.0;
    std::string strVal;
    std::vector<JsonValue> arrVal;
    std::map<std::string, JsonValue> objVal;

    bool isNull() const { return type == Type::Null; }
    bool isBool() const { return type == Type::Bool; }
    bool isNumber() const { return type == Type::Number; }
    bool isString() const { return type == Type::String; }
    bool isArray() const { return type == Type::Array; }
    bool isObject() const { return type == Type::Object; }

    bool has(const std::string& key) const {
        return type == Type::Object && objVal.find(key) != objVal.end();
    }

    const JsonValue* get(const std::string& key) const {
        if (type != Type::Object) return nullptr;
        auto it = objVal.find(key);
        return (it != objVal.end()) ? &it->second : nullptr;
    }

    std::string asString(const std::string& def = "") const {
        return type == Type::String ? strVal : def;
    }

    bool asBool(bool def = false) const {
        return type == Type::Bool ? boolVal : def;
    }

    double asDouble(double def = 0.0) const {
        return type == Type::Number ? numVal : def;
    }

    float asFloat(float def = 0.0f) const {
        return type == Type::Number ? static_cast<float>(numVal) : def;
    }

    int asInt(int def = 0) const {
        return type == Type::Number ? static_cast<int>(numVal) : def;
    }

    std::string getString(const std::string& key, const std::string& def = "") const {
        const JsonValue* v = get(key);
        return v ? v->asString(def) : def;
    }

    bool getBool(const std::string& key, bool def = false) const {
        const JsonValue* v = get(key);
        return v ? v->asBool(def) : def;
    }

    int getInt(const std::string& key, int def = 0) const {
        const JsonValue* v = get(key);
        return v ? v->asInt(def) : def;
    }

    float getFloat(const std::string& key, float def = 0.0f) const {
        const JsonValue* v = get(key);
        return v ? v->asFloat(def) : def;
    }
};

bool parseJsonString(const std::string& text, JsonValue& out, std::string& errorOut);
bool parseJsonFile(const std::string& path, JsonValue& out, std::string& errorOut);

} // namespace vc
