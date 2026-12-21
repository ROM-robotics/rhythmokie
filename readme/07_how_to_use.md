# Rhythmokie အသုံးပြုနည်း

Linux အတွက် [Docker image build](01_how_to_build_docker_image.md) နဲ့
[AppImage build](02_how_to_build_appimage.md) ကို အဆင့်လိုက်လုပ်ပါ။
Windows portable ZIP အတွက် [Windows build guide](06_windows_build.md) ကို ကြည့်ပါ။

## App ဖွင့်ခြင်း

Linux မှာ—

```bash
chmod +x build/Rhythmokie-x86_64.AppImage
./build/Rhythmokie-x86_64.AppImage
```

FUSE မရှိရင် `APPIMAGE_EXTRACT_AND_RUN=1 ./build/Rhythmokie-x86_64.AppImage` သုံးပါ။
Windows မှာ ZIP ကို folder တစ်ခုထဲ အပြည့် extract လုပ်ပြီး `Rhythmokie.exe` ဖွင့်ပါ။
`_internal` folder ကို executable နဲ့အတူထားပါ။

## သီချင်းထည့်ခြင်းနဲ့ ရွေးဆိုခြင်း

1. YouTube queue & library tab မှာ YouTube song links တွေကို တစ်ကြောင်းတစ်ခု ထည့်ပါ။
2. Add to queue → Start / Resume နှိပ်ပါ။ တစ်ပုဒ်ပြီးမှ နောက်တစ်ပုဒ် process လုပ်ပါတယ်။
3. Ready ဖြစ်တဲ့သီချင်းကို ရွေးပြီး Sing selected နှိပ်ပါ။ သီချင်းတစ်ပုဒ်လုံးရဲ့ chord window
   ဖွင့်ပေးပြီး playback စပါတယ်။ Queue က နောက်သီချင်းကို ဆက်လုပ်နိုင်ပါတယ်။
4. Local audio သုံးချင်ရင် Local audio tools → Open song → Prepare song လုပ်ပါ။

Vocal On/Off က မူလအဆိုတော်သံ ဖျောက်/ထည့်ပါတယ်။ Rhythm On/Off က rhythm guitar ကိုပဲ
ဖျောက်/ထည့်ပါတယ်။ Lead guitar၊ drums နဲ့ bass ကို ဖျောက်ခိုင်းတဲ့ control မဟုတ်ပါ။
AI separation မပြည့်စုံနိုင်လို့ lead guitar အသံတချို့ ရောပါနိုင်ပါတယ်။

**Play/Pause** နဲ့ ခဏရပ်/ဆက်ဖွင့်နိုင်ပြီး **Stop** က သီချင်းကိုရပ်ကာ အစအချိန် ပြန်ထားပါတယ်။
Main window နဲ့ chord/lyrics window နှစ်ခုစလုံးမှာ Stop ပါပါတယ်။ Stop နှိပ်ခြင်းက queue processing
ကို မရပ်ပါ။ Queue အတွက် Cancel current / Pause after current controls ကို သုံးပါ။

## Lyrics နဲ့ မူရင်း chords link ထည့်ခြင်း

1. Main window ရဲ့ **သီချင်းစာသားရှာရန်** button က `https://studiomaj7.com/songs` ကို
   browser မှာဖွင့်ပေးပါတယ်။ သက်ဆိုင်ရာသီချင်းကို ရှာပါ။
2. App မှာ သက်ဆိုင်တဲ့ ready သီချင်းကို Sing selected နဲ့ဖွင့်ပါ။ Link field အောက်က
   **Chords / lyrics for: သီချင်းအမည်** ကို စစ်ပါ။ Library row ရွေးရုံနဲ့ လက်ရှိသီချင်း မပြောင်းပါ။
3. `https://studiomaj7.com/songs/2156/` လို song URL ကို optional link field ထဲ ထည့်ပြီး
   **Load chords / lyrics** နှိပ်ပါ။ Import က background မှာ လုပ်တာမို့ playback ဆက်သုံးနိုင်ပါတယ်။
4. Chord/lyrics window မှာ မူရင်းစာသားနဲ့ မူရင်း chord တွေ၊ AI chord timeline ကို သီးခြားမြင်ရပါမယ်။
   မူရင်း chord ကို စာသားနဲ့ တွဲပြထားပြီး လက်ရှိ AI chord / sheet chord နှစ်ခုစလုံး animate လုပ်ပါတယ်။

Link မထည့်ထားရင် lyrics မပြပါ။ AI ခန့်မှန်း chord timeline ပဲပြပါတယ်။ Fake/demo စာသား မသုံးတော့ပါ။
သိမ်းပြီးသား link ကို ဖယ်ချင်ရင် **AI chords only** ကို နှိပ်ပါ။ နောက်ဖွင့်ချိန်မှာလည်း ဖယ်ထားတာကို မှတ်မိပါတယ်။
Import မအောင်မြင်ရင် အရင်သိမ်းထားတဲ့ sheet ကို ဆက်ထိန်းထားပြီး error ကို main status မှာပြပါတယ်။

## Animation timing ချိန်ခြင်း

StudioMaj7 sheet တွေမှာ သီချင်း playback timestamps မပါပါ။ Source chords ရဲ့ အစဉ်ကို AI chord
အစဉ်နဲ့ တွဲပြီး timing ခန့်မှန်းပါတယ်။ ဒါကြောင့် **Sheet timing: ခန့်မှန်းထားပါတယ်** လို့ ပြထားပါတယ်။
တခြား recording၊ instrumental intro၊ section အထပ်၊ repeat signs တွေကြောင့် timing ကွာနိုင်ပါတယ်။

စာကြောင်းတစ်ကြောင်းရဲ့အချိန်ကို ချိန်ဖို့—

1. အပေါ်က line dropdown မှာ သက်ဆိုင်ရာစာကြောင်းကို ရွေးပါ။
2. သီချင်းကို အဲဒီစာကြောင်းစမယ့်နေရာအထိ ဖွင့်/seek လုပ်ပြီး pause ချပါ။
3. **ဒီစာကြောင်းကို လက်ရှိအချိန်နဲ့ sync လုပ်ရန်** နှိပ်ပါ။
4. လိုတဲ့ စာကြောင်းတွေကို ဆက်ချိန်နိုင်ပါတယ်။ စာကြောင်းအစဉ်နဲ့ အချိန်အစဉ် တိုးရပါမယ်။

Sync ချထားတဲ့အချိန်တွေကြားမှာ ခန့်မှန်းဖြည့်ပါတယ်။ Vocal စာလုံးတစ်လုံးချင်းကို အတိအကျ
ခွဲခြားထားခြင်း မဟုတ်ပါ။ မူရင်း sheet chord နဲ့ AI chord က သီးခြားဒေတာဖြစ်လို့ မတူနိုင်ပါတယ်။
Follow playback ကို ပိတ်ထားရင် အလိုအလျောက် scroll မလုပ်တော့လို့ စာသားတစ်ပုဒ်လုံး လွတ်လပ်စွာကြည့်နိုင်ပါတယ်။
Timestamp/chord ကိုနှိပ်ပြီး seek လုပ်နိုင်သလို Space နဲ့ Play/Pause လုပ်နိုင်ပါတယ်။
ကိုယ့် TXT/LRC ရှိရင် Lyrics → Load lyrics နဲ့ ထည့်နိုင်ပါတယ်။ LRC မှာပါပြီးသား timestamps ကို သုံးပါတယ်။

## User data သိမ်းထားတဲ့နေရာ

Default library က user ရဲ့ `Music/Rhythmokie/library` ပါ။ Choose folder နဲ့ ပြောင်းနိုင်ပါတယ်။
YouTube သီချင်းတစ်ပုဒ်အတွက်—

```text
library/
  library.sqlite3
  songs/<youtube-id>/
    source.<audio-format>
    user_lyrics.json       Imported link, lyrics, original chords, manual sync points
    source-practice-*/
      vocal_*_rhythm_*.wav
      chords.json          AI-generated chords/key/BPM
      lyrics.json          No supplied link ဆိုရင် empty lyrics metadata
      practice.json
  .stems/
```

Local audio ရဲ့ sheet ကို user app-data directory ရဲ့ `song-sheets/` ထဲ source path အလိုက်
သိမ်းပါတယ်။ Link field အောက်က **Chords / lyrics for** စာသားပေါ် pointer တင်ရင် သိမ်းမယ့်
JSON path ကို tooltip မှာ တွေ့နိုင်ပါတယ်။

Lyrics၊ original chords၊ AI chord data၊ sync points နဲ့ song library တွေကို user computer မှာပဲ
သိမ်းပါတယ်။ Container image၊ Windows ZIP နဲ့ repository ထဲ ထည့်သွင်းဖြန့်ဝေခြင်း မလုပ်ပါ။
Imported sheet ရှိပြီးသားဆိုရင် နောက်တစ်ခါ ဖွင့်ဖို့ website ကို ပြန်ဆက်သွယ်စရာ မလိုပါ။
YouTube song အသစ် download နဲ့ sheet link အသစ် import လုပ်ချိန်မှာ internet လိုပါတယ်။
