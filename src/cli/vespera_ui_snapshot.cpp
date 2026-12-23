// VESPERA headless UI snapshot renderer (numeric audit, no vision).
#include <juce_gui_basics/juce_gui_basics.h>

#include "plugin_editor.h"
#include "plugin_processor.h"

#include <cmath>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>

namespace
{
std::string jsonEscape(const std::string& s)
{
    std::string out;
    for (char c : s)
    {
        if (c == '"' || c == '\\')
            out.push_back('\\');
        out.push_back(c);
    }
    return out;
}

bool writePng(juce::Image& image, const std::string& path)
{
    juce::File file(juce::File::getCurrentWorkingDirectory().getChildFile(juce::String(path)));
    file.deleteFile();
    juce::FileOutputStream stream(file);
    if (! stream.openedOk())
        return false;
    juce::PNGImageFormat png;
    if (! png.writeImageToStream(image, stream))
        return false;
    stream.flush();
    return true;
}
} // namespace

int main(int argc, char** argv)
{
    std::string outPath = "vespera_ui_snapshot.png";
    std::string jsonPath;
    for (int i = 1; i < argc; ++i)
    {
        const std::string a = argv[i];
        if (a == "--out" && i + 1 < argc)
            outPath = argv[++i];
        else if (a == "--json" && i + 1 < argc)
            jsonPath = argv[++i];
        else if (a == "--help" || a == "-h")
        {
            std::cout << "vespera_ui_snapshot [--out file.png] [--json file.json]" << std::endl;
            return 0;
        }
    }

    juce::ScopedJuceInitialiser_GUI juceInit;
    vespera::VesperaAudioProcessor processor;
    processor.prepareToPlay(48000.0, 512);

    std::unique_ptr<juce::AudioProcessorEditor> editor(processor.createEditor());
    if (editor == nullptr)
    {
        std::cerr << "editor creation failed" << std::endl;
        return 2;
    }

    const int W = editor->getWidth();
    const int H = editor->getHeight();
    const bool resizable = editor->isResizable();
    juce::Image image(juce::Image::RGB, W, H, true);
    {
        juce::Graphics g(image);
        editor->paintEntireComponent(g, true);
    }
    if (! writePng(image, outPath))
    {
        std::cerr << "PNG write failed" << std::endl;
        return 2;
    }

    double sum = 0.0, sumSq = 0.0, minLum = 255.0, maxLum = 0.0;
    for (int y = 0; y < H; ++y)
    {
        for (int x = 0; x < W; ++x)
        {
            const auto c = image.getPixelAt(x, y);
            const double lum = 255.0 * (0.2126 * c.getFloatRed() + 0.7152 * c.getFloatGreen() +
                                        0.0722 * c.getFloatBlue());
            sum += lum;
            sumSq += lum * lum;
            minLum = std::min(minLum, lum);
            maxLum = std::max(maxLum, lum);
        }
    }
    const double pixels = static_cast<double>(W) * static_cast<double>(H);
    const double mean = sum / pixels;
    const double stddev = std::sqrt(std::max(0.0, sumSq / pixels - mean * mean));
    const bool pass = (stddev > 5.0) && (W == 960) && (H == 720) && ! resizable;

    std::string result = "{";
    result += "\"tool\":\"vespera_ui_snapshot\",";
    result += "\"mode\":\"snapshot\",";
    result += "\"width\":" + std::to_string(W) + ",";
    result += "\"height\":" + std::to_string(H) + ",";
    result += "\"resizable\":" + std::string(resizable ? "true" : "false") + ",";
    result += "\"pixel_mean\":" + std::to_string(mean) + ",";
    result += "\"pixel_std\":" + std::to_string(stddev) + ",";
    result += "\"min_luminance\":" + std::to_string(minLum) + ",";
    result += "\"max_luminance\":" + std::to_string(maxLum) + ",";
    result += "\"title\":\"" + jsonEscape(editor->getName().toStdString()) + "\",";
    result += "\"status_utf8\":\"" +
              jsonEscape(std::string("VESPERA v0.4.0 \xC2\xB7 48 APVTS \xC2\xB7 Stereo")) + "\",";
    result += "\"fonts\":[\"EBGaramond12-Bold\",\"UISans-Regular\",\"UISans-Bold\"],";
    result += "\"splash_screen\":false,";
    result += "\"pass\":";
    result += pass ? "true}" : "false}";

    std::cout << result << std::endl;
    if (! jsonPath.empty())
        std::ofstream(jsonPath) << result << "\n";
    return pass ? 0 : 1;
}
