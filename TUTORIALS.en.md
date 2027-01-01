# In-app tutorials

[Home](README.en.md) · [فارسی](TUTORIALS.md) · [1.14.665](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/tutorials-live-1.14.665)

[First page from upload to download](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/first-page.mp4) · [Open a direct link in Manga Cloud](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/cloud-direct.mp4)

Step-by-step captures from the web app and Cloud launcher with synthetic narration and captions. The first lesson runs recognition, cleanup and typesetting in the app. A local service supplies prepared translations for this page. The demo address and dummy key are examples only.

[All 42 narrated English videos](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/Manga-InApp-en.zip)

Extract the ZIP and open `index.html` to search or play the videos. If your mobile browser restricts local playback, open the MP4 files directly.

[Practice page](examples/before.jpg) · [Build an APK on Linux, earlier narrated edition](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-1.14.665/03-build-en.mp4)

## Settings guide

These clips show where to find settings and what they do. Available controls depend on your provider and device.

### Languages and input

| Video | What it does | Length |
|---|---|---|
| [1. Interface language](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/01-interface.mp4) | Switch the menus independently of the translation language. | 0:11 |
| [2. Translation language](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/02-target.mp4) | Choose the language to print in the bubbles. Set Persian for an English-to-Persian chapter. | 0:11 |
| [3. File input](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/03-upload.mp4) | Select loose pages together for one chapter. Use separate ZIPs to keep chapters apart. | 0:11 |
| [4. Chapter links](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/04-links.mp4) | Add a direct chapter URL on each line. A link to the site homepage does not identify a chapter. | 0:11 |
| [5. Sources](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/05-sources.mp4) | Find Bookmarks and the search button under Sources. | 0:11 |
| [6. OCR language](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/06-ocr.mp4) | Match the lettering on the page. A Korean comic already translated into English needs English OCR. | 0:11 |

### Providers and models

| Video | What it does | Length |
|---|---|---|
| [7. AI provider](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/07-provider.mp4) | Choose the service that receives the text. When you switch providers, check the model list again. | 0:11 |
| [8. Gemini mode](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/08-gemini-mode.mp4) | Free mode needs internet and may send several requests. Key mode requires a valid Gemini API key. | 0:11 |
| [9. Custom API URL](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/09-endpoint.mp4) | With Custom selected, enter the endpoint from your provider. Check the domain before adding a key. | 0:11 |
| [10. API keys](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/10-keys.mp4) | Use a key issued by the selected provider in a trusted environment. Keep it out of screenshots and public links. | 0:11 |
| [11. Test connection](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/11-key-test.mp4) | Locate the key test. The example uses a dummy key and does not test a live account. | 0:11 |
| [12. Model selection](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/12-model.mp4) | Pick a model your account can access. For custom models, use the exact model ID from your provider. | 0:11 |
| [13. Temperature](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/13-temperature.mp4) | On supported models, lower values usually produce more consistent phrasing. Compare one page first. | 0:11 |
| [14. Top P](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/14-top-p.mp4) | Higher values let supported models consider more alternatives. Hold temperature fixed while comparing. | 0:11 |

### Output and fonts

| Video | What it does | Length |
|---|---|---|
| [15. Output format](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/15-format.mp4) | Pick PDF to read the chapter as a document. Choose ZIP to work with individual page images. | 0:11 |
| [16. Image quality](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/16-quality.mp4) | Higher JPEG quality usually keeps more detail and makes a larger file. Try a value near 90 first. | 0:11 |
| [17. Main font](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/17-font.mp4) | Use a font with the target script. If you see empty boxes, change the font or return to automatic selection. | 0:11 |
| [18. Tone fonts](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/18-tone.mp4) | Assign a bold font to shouting and enable that tone. Leave regular dialogue on the main font. | 0:11 |

### Processing and requests

| Video | What it does | Length |
|---|---|---|
| [19. OCR workers](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/19-workers.mp4) | More workers can read several regions of a single image at once. Reduce the count if memory runs low. | 0:11 |
| [20. Bubbles per request](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/20-bubbles.mp4) | Controls dialogue count in batch mode. It does not split a chapter that uses a single stream. | 0:11 |
| [21. Parallel batches](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/21-parallel.mp4) | Sets concurrency for batch translation. Raising it does not parallelize a single chapter stream. | 0:11 |
| [22. Request timeout](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/22-timeout.mp4) | Allow more time for slow responses. The engine can extend the timeout for a long chapter. | 0:11 |
| [23. Maximum attempts](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/23-retries.mp4) | Caps attempts in modes that support retries. This does not force a second request in single-stream mode. | 0:11 |
| [24. Request delay](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/24-delay.mp4) | Add a pause between requests when the provider limits request rates. This cannot increase your quota. | 0:11 |

### Reading, cleanup and diagnostics

| Video | What it does | Length |
|---|---|---|
| [25. Reading order](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/25-order.mp4) | Check the order after selecting a target language. Choose RTL if the speech bubbles should be read from the right. | 0:11 |
| [26. Text removal](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/26-cleanup.mp4) | OpenCV is fast on plain bubbles. Try LaMa on a patterned background and compare the result. | 0:11 |
| [27. Two-pass OCR](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/27-two-pass.mp4) | Detect text regions first, then read the text inside them again. This may improve accuracy at a cost in time. | 0:11 |
| [28. Deep thinking](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/28-thinking.mp4) | Asks compatible models to spend more effort reasoning. Responses may take longer or cost more. | 0:11 |
| [29. Safety settings](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/29-safety.mp4) | On some Google models this requests less restrictive filtering. Leave it off to keep the usual settings. | 0:11 |
| [30. Test mode](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/30-test.mp4) | Preview detection and layout with sample dialogue. Turn Test mode off when you want a real translation. | 0:11 |
| [31. Remove text only](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/31-erase.mp4) | Erase detected lettering without adding translations. Use this when you plan to typeset the page yourself. | 0:11 |
| [32. Debug mode](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/32-debug.mp4) | Inspect detection boxes in the debug output to investigate missing text. Save the normal output separately. | 0:11 |
| [33. Processing device](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/33-device.mp4) | See where the CPU status appears when GPU selection is unavailable. | 0:11 |

### Tokens, glossary and prompts

| Video | What it does | Length |
|---|---|---|
| [34. Output token limit](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/34-tokens.mp4) | If a long response is cut short, check the model limit. A value beyond that limit cannot guarantee a longer reply. | 0:11 |
| [35. Custom token limit](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/35-custom-tokens.mp4) | Choose Custom to enter a value outside the presets. The field accepts at least 1,024. The provider can impose its own limit. | 0:11 |
| [36. Glossary](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/36-glossary.mp4) | Separate a name and its preferred translation with an equals sign. Add each mapping on a new line for consistency. | 0:11 |
| [37. Story memory](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/37-memory.mp4) | Up to ten dialogue pairs from the previous numbered chapter can provide context. Keep series names consistent. | 0:11 |
| [38. Prompt style](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/38-style.mp4) | Try Lite on smaller models. Choose Professional for a more detailed set of translation instructions. | 0:11 |
| [39. Translation prompt](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/39-prompt.mp4) | Specify the tone while keeping the required response structure. An empty field uses the automatic prompt. | 0:11 |
| [40. Backup and restore](https://raw.githubusercontent.com/amirwolf512k/Manga-AutoTranslate/refs/tags/tutorials-live-1.14.665/en/40-backup.mp4) | Export a backup before making changes. Only restore trusted files and keep backups private. | 0:11 |

## Older edition

Earlier illustrated clips, including the silent GitHub sign-in walkthrough, remain in the [archive](https://github.com/amirwolf512k/Manga-AutoTranslate/releases/tag/tutorials-1.14.665).
