# 🙏 100% FREE Automatic Animated Shree Hanuman Ji Instagram Reels

Yeh project **bilkul FREE (₹0)** mein roz **subah (9:00 AM IST)** aur **shaam (7:00 PM IST)** ek fresh **Animated Shree Hanuman Ji Hindi Reel** banakar **Instagram par automatically live** karta hai — **PC/phone band (offline) ho tab bhi!**

> **Animated Hanuman Ji Artworks:** Apni 9:16 Hanuman Ji devotional artworks [assets/hanuman/README.md](assets/hanuman/README.md) ke guide se bana kar `assets/hanuman/` folder mein rakh dein — system unpar **smooth Ken Burns zoom/pan + divine golden rays + floating diya embers + word-by-word Hindi captions** laga dega! (Jab tak images add na hon, built-in **Surya Mandala + Himalayan Peaks + Golden Gada (`॥ श्री राम ॥`)** animated background automatically chalta rahega.)

---

## ✨ Isme kya-kya FREE use hota hai?

| Kaam | Tool (100% Free) | API Key chahiye? |
|---|---|---|
| **Topic + Hindi Script** | **Gemini API Free Tier** (ya built-in 20 Hindi scripts fallback) | Optional (Free key) |
| **Hindi Voiceover** | **`edge-tts`** (`hi-IN-MadhurNeural` Male / `hi-IN-SwaraNeural` Female) | Nahi ❌ |
| **Background Music** | **FFmpeg** synthesized soft ambient pad (copyright-free 100%) | Nahi ❌ |
| **Animation + Subtitles** | **Playwright Chromium** + `Noto Sans Devanagari` + word-by-word highlight | Nahi ❌ |
| **Video Public URL Hosting** | **GitHub Pages** (`gh-pages` branch, zero extra account!) ya **Cloudinary Free** | Nahi ❌ |
| **Auto Upload to Instagram** | **Official Meta Instagram Graph API** | Haan (Free Token) |
| **Roz Subah & Shaam Schedule** | **GitHub Actions Cron** (2,000 free mins/month) | Nahi ❌ |

> **Tip:** Public GitHub repository par GitHub Actions **unlimited free** hota hai! Private repo par bhi 2,000 mins/month free milte hain (1 Reel mein sirf ~1.5–2 mins lagte hain, yaani mahine mein ~120 mins).

---

## 🚀 Setup Guide (Step-by-Step)

### Step 1: Code ko GitHub par Push karo
Apne GitHub account par ek **new repository** banao (e.g., `hindi-reels-bot`) aur is folder (`d:\wamp64\www\insta`) ka code push karo:

```powershell
git init
git add .
git commit -m "Initial Hindi motivational Reels automation"
git branch -M main
git remote add origin https://github.com/<AAPKA_USERNAME>/hindi-reels-bot.git
git push -u origin main
```

### Step 2: Pehla FREE Test Run (Bina Instagram Connect Kiye!)
1. GitHub repo me **Actions** tab kholo.
2. Left side se **Daily Hindi Motivational Reels** select karo.
3. **Run workflow** dabao → `publish_mode: dry_run` rehne do → **Run workflow**!
4. ~2 minute mein run green ho jayega.
5. Neeche **Artifacts** section se **`hindi-reel-1`** download karke apni pehli **animated Hindi voice Reel** dekh lo! 🎉

*(Note: Agar repo **private** hai aur GitHub Pages free mein use karna hai, to repo ko **Public** rakho ya optional **Cloudinary Free** account use kar lo — bina credit card ke free hai!)*

---

### Step 3: GitHub Pages Enable Karo (Free Public Video URL ke liye)
Instagram API ko video upload karne ke liye ek **direct public HTTPS link** chahiye.
1. Ek baar **live** mode (ya dummy `gh-pages` branch) chalne ke baad:
2. Repo **Settings → Pages** jao.
3. **Source:** `Deploy from a branch`
4. **Branch:** `gh-pages` → `/ (root)` → **Save**.

Hamara code **har run par** `gh-pages` branch par sirf **1 single latest `.mp4`** rakhta hai (force-push orphan branch), isliye repo ka size hamesha chhota (~4 MB) rehta hai!

*(Alternative: Agar aap **Cloudinary Free** use karna chaho to `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` secrets daal do — system automatically Cloudinary use karega!)*

---

### Step 4: Unlimited Fresh Topics ke liye Free Gemini API Key (Optional)
1. [Google AI Studio](https://aistudio.google.com/apikey) par jao aur free API key banao.
2. GitHub Repo **Settings → Secrets and variables → Actions → Secrets → New repository secret**:
   - Name: `GEMINI_API_KEY`
   - Value: *(apni key paste karo)*

*(Agar ye key nahi daloge to bhi built-in 20 curated Hindi motivational scripts se video banti rahegi!)*

---

### Step 5: Official Meta Instagram Graph API Setup (Free & Safe)
> ⚠️ **Kabhi bhi unofficial password-login scripts use mat karo — account ban ho sakta hai.** Official Meta Graph API 100% safe hai.

1. Apne Instagram account ko **Business** account mein convert karo (Instagram App → Settings → Account type and tools → Switch to professional account → Business).
2. Apne Instagram Business account ko ek **Facebook Page** se link karo.
3. [Meta for Developers](https://developers.facebook.com/apps/) par jao → **Create App** → **Business** type app banao.
4. App Dashboard mein **Instagram** / **Graph API Explorer** kholo.
5. Ye permissions select karke Token generate karo:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_show_list`
   - `pages_read_engagement`
6. Apna **Instagram Business User ID** (`IG_USER_ID`) nikalo:
   - Graph API Explorer me run karo: `GET /me/accounts?fields=id,name,instagram_business_account`
   - Jo `instagram_business_account.id` mile wahi aapka `IG_USER_ID` hai.
7. Short-lived token ko **Long-Lived Token** (60 din valid — ya Business Manager System User Token jo expire nahi hota) mein convert karo.
8. GitHub Repo **Settings → Secrets and variables → Actions → Secrets** me add karo:
   - `IG_USER_ID` = *(aapka Instagram Business ID)*
   - `IG_ACCESS_TOKEN` = *(aapka Long-Lived / System User Access Token)*

---

### Step 6: Apna Branding & Full AUTO Mode On Karo!
GitHub Repo **Settings → Secrets and variables → Actions → Variables** mein ye add karo:

| Variable Name | Example Value | Kaam |
|---|---|---|
| `PUBLISH_MODE` | `live` | `dry_run` se **full auto live** karne ke liye |
| `BRAND_HANDLE` | `@aapka_insta_handle` | Video ke neeche watermark |
| `BRAND_TAGLINE` | `रोज़ नई सोच • नई शुरुआत` | Watermark ke neeche line |
| `TTS_VOICE` | `hi-IN-MadhurNeural` | Male (`hi-IN-MadhurNeural`) ya Female (`hi-IN-SwaraNeural`) |

Bas! Ab har din:
- 🌅 **Subah 9:00 AM IST** (`30 3 * * *` UTC) → Fresh morning Hindi Reel **automatically live!**
- 🌙 **Shaam 7:00 PM IST** (`30 13 * * *` UTC) → Fresh evening Hindi Reel **automatically live!**

*(GitHub Actions cron server load ke kaaran kabhi-kabhi 5–15 minute late start ho sakta hai, jo bilkul normal hai.)*

---

## 🎵 Custom Background Music Lagana (Optional)
Agar aap apni pasand ka koi **copyright-free `.mp3`** use karna chahte ho, to bas use `assets/bg_music.mp3` naam se rakh kar repo me push kar do — code automatically use low volume + smooth fade-in/out ke saath mix kar dega!

---

## 🕐 Timing Change Kaise Karein?
`.github/workflows/daily_reel.yml` mein `cron:` lines edit karo (UTC = IST minus 5 ghante 30 min):
- Subah 7:00 AM IST → `30 1 * * *`
- Subah 8:00 AM IST → `30 2 * * *`
- Subah 9:00 AM IST → `30 3 * * *`
- Shaam 6:00 PM IST → `30 12 * * *`
- Shaam 7:00 PM IST → `30 13 * * *`
- Raat 8:00 PM IST → `30 14 * * *`
