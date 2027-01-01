#include "preset_manager.h"

#include "plugin_processor.h"
#include "sprite_mip_cache.h"

namespace vespera
{
PresetManager::PresetManager(VesperaAudioProcessor& processor,
                             juce::AudioProcessorValueTreeState& apvts,
                             juce::UndoManager& undoManager)
    : processor_(processor), apvts_(apvts), undoManager_(undoManager)
{
    loadFactoryPresets();
    loadUserPresets();
}

juce::File PresetManager::userPresetDirectory() const
{
    return juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory)
        .getChildFile("Vespera")
        .getChildFile("Presets");
}

juce::String PresetManager::sanitizeFileName(const juce::String& name)
{
    juce::String out;
    for (auto c : name)
    {
        if (juce::CharacterFunctions::isLetterOrDigit(c) || c == '-' || c == '_')
            out << c;
        else if (c == ' ')
            out << '_';
    }
    if (out.isEmpty())
        out = "User_Preset";
    return out;
}

void PresetManager::loadFactoryPresets()
{
    presets_.clear();
    const juce::var root = juce::JSON::parse(SpriteMipCache::presetsJsonText());
    if (auto* arr = root.getProperty("presets", {}).getArray())
    {
        for (const auto& pv : *arr)
        {
            FactoryPreset p;
            p.id = pv.getProperty("id", "").toString();
            p.name = pv.getProperty("name", "").toString();
            p.category = pv.getProperty("category", "").toString();
            p.description = pv.getProperty("description", "").toString();
            const auto params = pv.getProperty("params", {});
            for (int i = 0; i < 48; ++i)
            {
                const auto key = juce::String(kParamSpecs[static_cast<size_t>(i)].id);
                const auto v = params.getProperty(key, {});
                p.values[static_cast<size_t>(i)] =
                    v.isVoid() ? kParamSpecs[static_cast<size_t>(i)].defaultValue
                               : static_cast<float>(v);
            }
            presets_.push_back(p);
        }
    }
    if (presets_.empty())
    {
        FactoryPreset init;
        init.id = "Init";
        init.name = "Init";
        init.category = "Init";
        for (int i = 0; i < 48; ++i)
            init.values[static_cast<size_t>(i)] = kParamSpecs[static_cast<size_t>(i)].defaultValue;
        presets_.push_back(init);
    }
    factoryCount_ = static_cast<int>(presets_.size());
}

void PresetManager::loadUserPresets()
{
    const auto dir = userPresetDirectory();
    if (! dir.isDirectory())
        return;
    juce::Array<juce::File> files;
    dir.findChildFiles(files, juce::File::findFiles, false, "*.json");
    files.sort();
    for (const auto& f : files)
    {
        const juce::var root = juce::JSON::parse(f.loadFileAsString());
        if (! root.isObject())
            continue;
        FactoryPreset p;
        p.id = root.getProperty("id", f.getFileNameWithoutExtension()).toString();
        p.name = root.getProperty("name", f.getFileNameWithoutExtension()).toString();
        p.category = root.getProperty("category", "User").toString();
        p.description = root.getProperty("description", "").toString();
        p.isUser = true;
        p.userFile = f;
        const auto params = root.getProperty("params", {});
        for (int i = 0; i < 48; ++i)
        {
            const auto key = juce::String(kParamSpecs[static_cast<size_t>(i)].id);
            const auto v = params.getProperty(key, {});
            p.values[static_cast<size_t>(i)] =
                v.isVoid() ? kParamSpecs[static_cast<size_t>(i)].defaultValue
                           : static_cast<float>(v);
        }
        presets_.push_back(p);
    }
}

const FactoryPreset& PresetManager::get(int index) const noexcept
{
    static const FactoryPreset empty {};
    if (index < 0 || index >= static_cast<int>(presets_.size()))
        return empty;
    return presets_[static_cast<size_t>(index)];
}

int PresetManager::findByName(const juce::String& name) const noexcept
{
    for (int i = 0; i < static_cast<int>(presets_.size()); ++i)
        if (presets_[static_cast<size_t>(i)].name == name)
            return i;
    return 0;
}

int PresetManager::currentIndex() const noexcept
{
    const int idx = findByName(processor_.currentPresetName());
    return idx >= 0 && idx < count() ? idx : 0;
}

bool PresetManager::isDirty() const noexcept
{
    return processor_.presetDirty();
}

void PresetManager::setParameterValue(int paramIndex, float actualValue)
{
    if (paramIndex < 0 || paramIndex >= 48)
        return;
    if (auto* param = apvts_.getParameter(kParamSpecs[static_cast<size_t>(paramIndex)].id))
    {
        const float norm = param->convertTo0to1(actualValue);
        param->setValueNotifyingHost(juce::jlimit(0.0f, 1.0f, norm));
    }
}

float PresetManager::getParameterValue(int paramIndex) const
{
    if (paramIndex < 0 || paramIndex >= 48)
        return 0.0f;
    if (auto* raw = apvts_.getRawParameterValue(kParamSpecs[static_cast<size_t>(paramIndex)].id))
        return raw->load();
    return 0.0f;
}

void PresetManager::notifyParameterGesture(int paramIndex, bool begin)
{
    if (paramIndex < 0 || paramIndex >= 48)
        return;
    if (auto* param = apvts_.getParameter(kParamSpecs[static_cast<size_t>(paramIndex)].id))
    {
        if (begin)
            param->beginChangeGesture();
        else
            param->endChangeGesture();
    }
}

std::array<float, 48> PresetManager::captureCurrentValues() const
{
    std::array<float, 48> values {};
    for (int i = 0; i < 48; ++i)
        values[static_cast<size_t>(i)] = getParameterValue(i);
    return values;
}

void PresetManager::applyValues(const std::array<float, 48>& values,
                                const juce::String& undoLabel, bool preserveMixLock)
{
    const float savedMix = getParameterValue(static_cast<int>(Param::SYS_MIX));
    undoManager_.beginNewTransaction(undoLabel);
    for (int i = 0; i < 48; ++i)
    {
        if (preserveMixLock && processor_.mixLocked()
            && i == static_cast<int>(Param::SYS_MIX))
            continue;
        notifyParameterGesture(i, true);
        setParameterValue(i, values[static_cast<size_t>(i)]);
        notifyParameterGesture(i, false);
    }
    if (preserveMixLock && processor_.mixLocked())
    {
        notifyParameterGesture(static_cast<int>(Param::SYS_MIX), true);
        setParameterValue(static_cast<int>(Param::SYS_MIX), savedMix);
        notifyParameterGesture(static_cast<int>(Param::SYS_MIX), false);
    }
}

void PresetManager::loadPreset(int index)
{
    if (index < 0 || index >= count())
        return;
    const auto& p = get(index);
    applyValues(p.values, "Load Preset " + p.name, true);
    processor_.setCurrentPreset(p.name, false);
}

void PresetManager::loadPresetByName(const juce::String& name)
{
    loadPreset(findByName(name));
}

void PresetManager::loadNext()
{
    const int n = count();
    if (n <= 0)
        return;
    loadPreset((currentIndex() + 1) % n);
}

void PresetManager::loadPrevious()
{
    const int n = count();
    if (n <= 0)
        return;
    loadPreset((currentIndex() + n - 1) % n);
}

void PresetManager::resetToInit()
{
    loadPreset(0);
}

int PresetManager::saveUserPreset(const juce::String& requestedName)
{
    juce::String name = requestedName.trim();
    if (name.isEmpty())
        name = "User " + juce::String(juce::Time::currentTimeMillis());
    const auto dir = userPresetDirectory();
    dir.createDirectory();
    const auto file = dir.getChildFile(sanitizeFileName(name) + ".json");

    juce::DynamicObject::Ptr obj = new juce::DynamicObject();
    obj->setProperty("id", "User_" + sanitizeFileName(name));
    obj->setProperty("name", name);
    obj->setProperty("category", "User");
    obj->setProperty("description", "User preset saved from VESPERA UI");
    juce::DynamicObject::Ptr params = new juce::DynamicObject();
    const auto values = captureCurrentValues();
    for (int i = 0; i < 48; ++i)
        params->setProperty(kParamSpecs[static_cast<size_t>(i)].id,
                            static_cast<double>(values[static_cast<size_t>(i)]));
    obj->setProperty("params", juce::var(params.get()));
    file.replaceWithText(juce::JSON::toString(juce::var(obj.get()), true));

    // Replace existing user entry with same file or append.
    for (int i = factoryCount_; i < count(); ++i)
    {
        if (presets_[static_cast<size_t>(i)].userFile == file)
        {
            presets_[static_cast<size_t>(i)].name = name;
            presets_[static_cast<size_t>(i)].values = values;
            processor_.setCurrentPreset(name, false);
            return i;
        }
    }
    FactoryPreset p;
    p.id = "User_" + sanitizeFileName(name);
    p.name = name;
    p.category = "User";
    p.description = "User preset";
    p.values = values;
    p.isUser = true;
    p.userFile = file;
    presets_.push_back(p);
    const int idx = count() - 1;
    processor_.setCurrentPreset(name, false);
    return idx;
}

int PresetManager::saveCurrentAsUser()
{
    return saveUserPreset(suggestName());
}

juce::String PresetManager::suggestName() const
{
    const auto base = current().name.isNotEmpty() ? current().name : juce::String("User");
    return base + " User";
}

bool PresetManager::deleteUserPreset(int index)
{
    if (index < factoryCount_ || index >= count())
        return false;
    const auto removed = presets_[static_cast<size_t>(index)];
    if (removed.userFile.existsAsFile())
        removed.userFile.deleteFile();
    const bool wasCurrent = processor_.currentPresetName() == removed.name;
    presets_.erase(presets_.begin() + index);
    if (wasCurrent)
        loadPreset(0);
    return true;
}
} // namespace vespera
