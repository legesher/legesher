---
title: Supported Languages
description: All 56 languages supported by Legesher for coding in your native language
---

Legesher currently supports **56 languages** for Python development. Each language pack consists of
Python's 39 keywords, 73 builtins, and 70 exceptions in the target language, enabling you to write fully functional Python
code in your native language.

<!-- VISUAL: [Demo 4] Grid showing the same code snippet in 6+ visually distinct languages (Arabic, Japanese, Chinese, Spanish, French, Hindi) -->

## Language Packs

All language packs currently have **experimental** status. Language packs are initially generated via Cohere's Aya models and then await community review before moving up to **reviewed** and **official** status.

| Code | Language   | Native Name      | RTL | Status       |
|------|------------|------------------|-----|--------------|
| am   | Amharic          | አማርኛ             | No  | Experimental |
| ar   | Arabic           | العربية          | Yes | Experimental |
| bn   | Bengali          | বাংলা            | No  | Experimental |
| bs   | Bosnian          | Bosanski         | No  | Experimental |
| ca   | Catalan          | Català           | No  | Experimental |
| cs   | Czech            | Čeština          | No  | Experimental |
| cy   | Welsh            | Cymraeg          | No  | Experimental |
| da   | Danish           | Dansk            | No  | Experimental |
| de   | German           | Deutsch          | No  | Experimental |
| el   | Greek            | Ελληνικά         | No  | Experimental |
| en   | English          | English          | No  | Experimental |
| es   | Spanish          | Español          | No  | Experimental |
| fa   | Persian          | فارسی            | Yes | Experimental |
| fi   | Finnish          | Suomi            | No  | Experimental |
| fr   | French           | Français         | No  | Experimental |
| ga   | Irish            | Gaeilge          | No  | Experimental |
| gd   | Scottish Gaelic  | Gàidhlig         | No  | Experimental |
| gl   | Galician         | Galego           | No  | Experimental |
| gu   | Gujarati         | ગુજરાતી         | No  | Experimental |
| he   | Hebrew           | עברית            | Yes | Experimental |
| hi   | Hindi            | हिन्दी           | No  | Experimental |
| hr   | Croatian         | Hrvatski         | No  | Experimental |
| hu   | Hungarian        | Magyar           | No  | Experimental |
| id   | Indonesian       | Bahasa Indonesia | No  | Experimental |
| it   | Italian          | Italiano         | No  | Experimental |
| ja   | Japanese         | 日本語           | No  | Experimental |
| kn   | Kannada          | ಕನ್ನಡ            | No  | Experimental |
| ko   | Korean           | 한국어           | No  | Experimental |
| lv   | Latvian          | Latviešu         | No  | Experimental |
| mk   | Macedonian       | Македонски       | No  | Experimental |
| ml   | Malayalam        | മലയാളം           | No  | Experimental |
| mn   | Mongolian        | Монгол           | No  | Experimental |
| ms   | Malay            | Bahasa Melayu    | No  | Experimental |
| my   | Burmese          | မြန်မာ           | No  | Experimental |
| ne   | Nepali           | नेपाली           | No  | Experimental |
| nl   | Dutch            | Nederlands       | No  | Experimental |
| no   | Norwegian        | Norsk            | No  | Experimental |
| pl   | Polish           | Polski           | No  | Experimental |
| pt   | Portuguese       | Português        | No  | Experimental |
| ro   | Romanian         | Română           | No  | Experimental |
| ru   | Russian          | Русский          | No  | Experimental |
| si   | Sinhala          | සිංහල            | No  | Experimental |
| sr   | Serbian          | Српски           | No  | Experimental |
| su   | Sundanese        | Basa Sunda       | No  | Experimental |
| sv   | Swedish          | Svenska          | No  | Experimental |
| sw   | Swahili          | Kiswahili        | No  | Experimental |
| te   | Telugu           | తెలుగు           | No  | Experimental |
| th   | Thai             | ไทย              | No  | Experimental |
| tl   | Filipino         | Filipino         | No  | Experimental |
| tr   | Turkish          | Türkçe           | No  | Experimental |
| uk   | Ukrainian        | Українська       | No  | Experimental |
| ur   | Urdu             | اردو             | Yes | Experimental |
| uz   | Uzbek            | O'zbek           | No  | Experimental |
| vi   | Vietnamese       | Tiếng Việt       | No  | Experimental |
| xh   | Xhosa            | isiXhosa         | No  | Experimental |
| zh   | Chinese          | 中文             | No  | Experimental |

## Python Version Support

All language packs support Python **3.10 through 3.14** using a version inheritance system. The base translations live in the 3.10 pack, and each subsequent Python version inherits those translations while adding any new keywords introduced in that version.

## Right-to-Left (RTL) Support

Arabic, Hebrew, Persian, and Urdu are right-to-left languages. Legesher translates RTL keywords the same as any other
language, and the VS Code extension's translation panel applies RTL text direction and alignment when
an RTL language is active.

<!-- VISUAL: [Demo 5] Screenshot of VS Code showing Arabic or Hebrew RTL code -->

## Translation Status

- **Experimental**: Translations are functional but have not yet been validated by native-speaking
  community members. This is the current status for all 56 packs.
- **Reviewed**: Translations have been reviewed and approved by native speakers. This status will be
  assigned after community validation (planned for v1.0.0).
- **Official**: A reviewed pack that has also passed a certified review and a screening of its terms.
  The criteria for this stage are still being defined.

A pack that is no longer maintained is marked **deprecated** and is excluded from active language
lists.

## Adding Your Language

If your language isn't listed above, you can contribute a new language pack. Each pack requires translating Python's keywords, builtins, and exceptions into your language. See the [contributing guide on GitHub](https://github.com/legesher/legesher/blob/main/CONTRIBUTING.md) for instructions.
