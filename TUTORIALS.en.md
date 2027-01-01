# Video tutorials

[Home](README.en.md) · [فارسی](TUTORIALS.md) · [1.14.665](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/tutorials-1.14.665)

Start with the first video to translate on an Android phone. For remote processing, start with Manga Cloud. The third video is for building the Android app from source.

| Video | Length | Audio |
|---|---|---|
| [Translate your first chapter on Android](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/01-first-chapter-en.mp4) | 0:54 | Synthesized English narration |
| [Set up Manga Cloud with GitHub](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/02-cloud-en.mp4) | 1:03 | On-screen text only |
| [Build a debug APK on Linux](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/03-build-en.mp4) | 0:54 | Synthesized English narration |

The tutorials use illustrated screens. Button positions can vary by device and version.

[Download all 86 videos and both offline packs in one ZIP, about 69 MiB](https://github.com/amirwolf512k/Manga-AutoTranslate/archive/refs/tags/tutorials-1.14.665.zip)

## Before you start

- **[Android app](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/app)** — Choose `MangaTranslator-universal.apk` if you are unsure of your CPU architecture. Match the OCR language to the lettering in the speech bubbles. The first example translates English into Persian.
- **[Manga Cloud](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/clouds)** — Enter only the code you requested in the app on [GitHub’s device page](https://github.com/login/device). The web link is public. Keep keys and private files out of the session. Select **End session** when finished and check the run in Actions.
- **[Linux build commands](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/Commands.txt)** — Follow the commands to build a debug APK. Set your actual SDK location in `local.properties`. Use the APK for testing only.

## 40 settings clips

[Download the English pack, about 13 MiB](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/Manga-Settings-en.zip) · Each clip lasts nine seconds and uses on-screen text without audio.

Extract the entire ZIP. Open `index.html` in a browser to search the clips and keep the `clips` directory next to it. If your mobile browser restricts local playback, open the MP4 files directly in that directory.

The values shown are examples. Some controls are available only on the web or for certain models.

### Languages and input

| # | Clip | What it does |
|---|---|---|
| 01 | [Interface language](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-01-interface-en.mp4) | Switch the menus to Persian. The translation language has its own setting. |
| 02 | [Translation language](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-02-target-en.mp4) | Choose the language to print in the bubbles. Set Persian for an English-to-Persian chapter. |
| 03 | [File input](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-03-upload-en.mp4) | Select loose pages together for one chapter. Use separate ZIPs to keep chapters apart. |
| 04 | [Chapter links](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-04-links-en.mp4) | Add a direct chapter URL on each line. A link to the site homepage does not identify a chapter. |
| 05 | [Sources](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-05-sources-en.mp4) | Bookmark a series for later. To translate it, select a chapter and add it to the input. |
| 06 | [OCR language](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-06-ocr-en.mp4) | Match the lettering on the page. A Korean comic already translated into English needs English OCR. |

### Providers and models

| # | Clip | What it does |
|---|---|---|
| 07 | [AI provider](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-07-provider-en.mp4) | Auto selects an available service. Pick a named provider if you need that service for this chapter. |
| 08 | [Gemini mode](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-08-gemini-mode-en.mp4) | Free mode needs internet and may send several requests. Key mode requires a valid Gemini API key. |
| 09 | [Custom API URL](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-09-endpoint-en.mp4) | With Custom selected, enter the endpoint from your provider. Check the domain before adding a key. |
| 10 | [API keys](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-10-keys-en.mp4) | Use a key issued by the selected provider in a trusted environment. Keep it out of screenshots and public links. |
| 11 | [Test connection](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-11-key-test-en.mp4) | Where available, run the key and model test before a full chapter. It can use part of your quota. |
| 12 | [Model selection](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-12-model-en.mp4) | Pick a model your account can access. For custom models, use the exact model ID from your provider. |
| 13 | [Temperature](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-13-temperature-en.mp4) | On supported models, lower values usually produce more consistent phrasing. Compare one page first. |
| 14 | [Top P](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-14-top-p-en.mp4) | Higher values let supported models consider more alternatives. Hold temperature fixed while comparing. |

### Output and fonts

| # | Clip | What it does |
|---|---|---|
| 15 | [Output format](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-15-format-en.mp4) | Pick PDF to read the chapter as a document. Choose ZIP to work with individual page images. |
| 16 | [Image quality](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-16-quality-en.mp4) | Higher JPEG quality usually keeps more detail and makes a larger file. Try a value near 90 first. |
| 17 | [Main font](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-17-font-en.mp4) | Use a font with the target script. If you see empty boxes, change the font or return to automatic selection. |
| 18 | [Tone fonts](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-18-tone-en.mp4) | Assign a bold font to shouting and enable that tone. Leave regular dialogue on the main font. |

### Processing and requests

| # | Clip | What it does |
|---|---|---|
| 19 | [OCR workers](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-19-workers-en.mp4) | More workers can read several regions of a single image at once. Reduce the count if memory runs low. |
| 20 | [Bubbles per request](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-20-bubbles-en.mp4) | Controls dialogue count in batch mode. It does not split a chapter that uses a single stream. |
| 21 | [Parallel batches](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-21-parallel-en.mp4) | Sets concurrency for batch translation. Raising it does not parallelize a single chapter stream. |
| 22 | [Request timeout](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-22-timeout-en.mp4) | Allow more time for slow responses. The engine can extend the timeout for a long chapter. |
| 23 | [Maximum attempts](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-23-retries-en.mp4) | Caps attempts in modes that support retries. This does not force a second request in single-stream mode. |
| 24 | [Request delay](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-24-delay-en.mp4) | Add a pause between requests when the provider limits request rates. This cannot increase your quota. |

### Reading, cleanup and diagnostics

| # | Clip | What it does |
|---|---|---|
| 25 | [Reading order](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-25-order-en.mp4) | Check the order after selecting a target language. Choose RTL if the speech bubbles should be read from the right. |
| 26 | [Text removal](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-26-cleanup-en.mp4) | OpenCV is fast on plain bubbles. Try LaMa on a patterned background and compare the result. |
| 27 | [Two-pass OCR](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-27-two-pass-en.mp4) | Detect text regions first, then read the text inside them again. This may improve accuracy at a cost in time. |
| 28 | [Deep thinking](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-28-thinking-en.mp4) | Asks compatible models to spend more effort reasoning. Responses may take longer or cost more. |
| 29 | [Safety settings](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-29-safety-en.mp4) | On some Google models this requests less restrictive filtering. Leave it off to keep the usual settings. |
| 30 | [Test mode](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-30-test-en.mp4) | Preview detection and layout with sample dialogue. Turn Test mode off when you want a real translation. |
| 31 | [Remove text only](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-31-erase-en.mp4) | Erase detected lettering without adding translations. Use this when you plan to typeset the page yourself. |
| 32 | [Debug mode](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-32-debug-en.mp4) | Inspect detection boxes in the debug output to investigate missing text. Save the normal output separately. |
| 33 | [Processing device](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-33-device-en.mp4) | Where available, GPU selection affects recognition and cleanup. The option can be hidden on unsupported devices. |

### Tokens, terminology and prompts

| # | Clip | What it does |
|---|---|---|
| 34 | [Output token limit](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-34-tokens-en.mp4) | If a long response is cut short, check the model limit. A value beyond that limit cannot guarantee a longer reply. |
| 35 | [Custom token limit](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-35-custom-tokens-en.mp4) | Choose Custom to enter a value outside the presets. The field accepts at least 1,024. The provider can impose its own limit. |
| 36 | [Glossary](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-36-glossary-en.mp4) | Separate a name and its preferred translation with an equals sign. Add each mapping on a new line for consistency. |
| 37 | [Story memory](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-37-memory-en.mp4) | Up to ten dialogue pairs from the previous numbered chapter can provide context. Keep series names consistent. |
| 38 | [Prompt style](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-38-style-en.mp4) | Try Lite on smaller models. Choose Professional for a more detailed set of translation instructions. |
| 39 | [Translation prompt](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-39-prompt-en.mp4) | Specify the tone while keeping the required response structure. An empty field uses the automatic prompt. |
| 40 | [Backup and restore](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/setting-40-backup-en.mp4) | Export a backup before making changes. Only restore trusted files and keep backups private. |
