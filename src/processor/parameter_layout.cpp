#include "parameter_layout.h"

#include "parameter_registry.h"

#include <cmath>

namespace vespera
{
namespace
{
juce::StringArray splitLabels(const char* labels)
{
    juce::StringArray result;
    if (labels == nullptr)
        return result;
    const juce::String utf8 = juce::String::fromUTF8(labels);
    result.addTokens(utf8, "|", "");
    return result;
}
} // namespace

juce::AudioProcessorValueTreeState::ParameterLayout createParameterLayout()
{
    juce::AudioProcessorValueTreeState::ParameterLayout layout;
    for (const auto& spec : kParamSpecs)
    {
        const juce::ParameterID id(spec.id, 1);
        const juce::String name = juce::String::fromUTF8(spec.displayName);
        switch (spec.type)
        {
            case ParamType::Float:
            {
                juce::NormalisableRange<float> range(spec.minValue, spec.maxValue);
                if (spec.logarithmic && spec.minValue > 0.0f && spec.maxValue > spec.minValue)
                    range.setSkewForCentre(std::sqrt(spec.minValue * spec.maxValue));
                layout.add(std::make_unique<juce::AudioParameterFloat>(id, name, range, spec.defaultValue));
                break;
            }
            case ParamType::Choice:
            {
                const juce::StringArray labels = splitLabels(spec.choiceLabels);
                jassert(labels.size() > 0);
                layout.add(std::make_unique<juce::AudioParameterChoice>(
                    id, name, labels, static_cast<int>(spec.defaultValue + 0.5f)));
                break;
            }
            case ParamType::Bool:
            {
                layout.add(std::make_unique<juce::AudioParameterBool>(id, name, spec.defaultValue >= 0.5f));
                break;
            }
        }
    }
    return layout;
}

} // namespace vespera
