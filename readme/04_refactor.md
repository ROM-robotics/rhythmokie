# Rhythmokie Refactor Plan

## လက်ရှိ ပြန်ချိန်ညှိထားသော architecture

```mermaid
flowchart TB
    subgraph UI["PySide6 UI"]
        MW["MainWindow<br/>tabs · playback · per-track toggles"]
        LP["LibraryPanel<br/>YouTube links · queue controls"]
        SS["SongSheetWindow<br/>fit lyrics · zoom scroll mode"]
        ST["SupportTab<br/>GPU Support Pack download + verify"]
        AO["Audio Output tab<br/>dual QAudioSink output"]
        MX["Future hardware input + MixerPanel"]
    end

    subgraph Q["Sequential Processing Queue"]
        QC["QueueController<br/>one runner · one active job"]
        LIB[("Library SQLite<br/>songs + status")]
        TASK["Ad-hoc task list<br/>local audio · sheet jobs"]
    end

    subgraph Worker["Isolated Worker Process"]
        JR["JobRunner<br/>QProcess JSON protocol"]
        WK["rhythmokie.worker"]
        YT["engine.youtube<br/>download audio"]
        PL["engine.pipeline<br/>route · export · analysis"]
        SP["engine.spleeter_separation<br/>default Spleeter 2stems · CPU ONNX"]
        UVR["engine.uvr_separation<br/>optional XLANCE MSR 8 models · CUDA required"]
        PR["engine.practice<br/>individual stems · remainder · modes"]
    end

    subgraph Data["User Computer Data"]
        SRC["Downloaded source audio"]
        STEM["Stem cache / exports"]
        LY["user_lyrics.json / sheets"]
    end

    subgraph Assets["Application Bundle / Runtime Downloads"]
        SPLEETER["Bundled Spleeter 2stems CPU ONNX<br/>~78.6 MB · MIT · SHA-256 verified"]
        GPUPACK["GPU Support Pack ZIP (runtime download)<br/>XLANCE MSR 8 models + CUDA runtime wheels"]
    end

    MW --> LP
    MW --> SS
    MW --> ST
    MW --> AO
    LP --> QC
    QC --> LIB
    QC --> TASK
    QC --> JR
    JR --> WK
    WK --> YT
    WK --> PL
    PL --> SP
    PL --> UVR
    WK --> PR
    YT --> SRC
    PL --> STEM
    PR --> STEM
    SP --> STEM
    UVR --> STEM
    SPLEETER --> SP
    GPUPACK -. runtime install .-> UVR
    AO --> STEM
    SS --> LY
    MX -.future.-> PL

    classDef ui fill:#FC532B,stroke:#B83214,color:#FFFFFF,stroke-width:2px;
    classDef queue fill:#6C5CE7,stroke:#3D2EB5,color:#FFFFFF,stroke-width:2px;
    classDef worker fill:#00A8A8,stroke:#006B6B,color:#FFFFFF,stroke-width:2px;
    classDef data fill:#F6C945,stroke:#A37A00,color:#242220,stroke-width:2px;
    classDef future fill:#D946EF,stroke:#8B1AA3,color:#FFFFFF,stroke-width:2px,stroke-dasharray: 5 5;
    class MW,LP,SS,ST,AO ui;
    class QC,LIB,TASK queue;
    class JR,WK,YT,PL,SP,UVR,PR worker;
    class SRC,STEM,LY,SPLEETER,GPUPACK data;
    class MX future;
```

## Processing queue အလုပ်လုပ်ပုံ

Worker က queue job တစ်ခုအတွင်း default အနေနဲ့ Spleeter 2stems (CPU) ONNX model ကို run ပြီး
Vocals/Instrumental stems နှစ်ခုကို သီချင်းအမည် folder ထဲ သိမ်းပါတယ်။ XLANCE MSR
multi-track/vocals-only ကို ရွေးရင် UVR6 model တွေကို အစဉ်လိုက် run ပြီး
Vocals/Guitar/Keys/Synth/Bass/Drums/Percussion/Orchestra နဲ့ Other remainder stem များ
ထုတ်ပါတယ်။ XLANCE MSR အတွက် NVIDIA CUDA GPU မဖြစ်မနေလိုပြီး CPU fallback မရှိပါ။
Queue က worker တစ်ခုတည်းကိုသာ အသုံးပြုလို့ model inference များ ထပ်တူမပြေးပါ။

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as MainWindow / LibraryPanel
    participant QC as QueueController
    participant DB as Library SQLite
    participant JR as JobRunner
    participant WK as Worker Process

    User->>UI: Add YouTube links / Prepare local song
    UI->>QC: add() / add_task()
    alt library song
        QC->>DB: INSERT status=queued
    else local job
        QC->>QC: append QueuedTask(status=queued)
    end
    UI->>QC: start()
    loop until queue empty or paused
        QC->>DB: next queued song OR next task
        QC->>QC: set active job (processing)
        QC->>JR: start(--library / --source ...)
        JR->>WK: spawn isolated process
        WK-->>JR: JSON progress events
        JR-->>QC: progress(message)
        QC-->>UI: status / progress
        WK-->>JR: result OR error
        alt success
            JR-->>QC: succeeded(result)
            QC-->>UI: task_succeeded / library refresh
        else failure or cancel
            JR-->>QC: failed / cancelled
            QC->>DB: status=failed/cancelled
            QC-->>UI: error shown · queue continues
        end
        QC->>QC: clear active · advance to next
    end
    UI-->>User: ready songs playable while queue runs
```

## Song sheet fit / zoom state

```mermaid
stateDiagram-v2
    [*] --> FitMode: web lyrics loaded
    FitMode: FitMode\nfont shrinks to fit entire sheet\nno scrollbars · static

    FitMode --> ZoomMode: Ctrl+wheel / pinch / zoom button
    ZoomMode: ZoomMode\nscrollbars enabled · manual scroll

    ZoomMode --> ZoomMode: zoom in/out
    ZoomMode --> FitMode: Fit / Ctrl+0 / zoom <= 100%

    classDef fit fill:#22C55E,stroke:#15803D,color:#FFFFFF;
    classDef zoom fill:#F59E0B,stroke:#B45309,color:#242220;
    class FitMode fit;
    class ZoomMode zoom;
```

## Refactor အကြံပြုချက်များ (ဆက်လက်)

| အပိုင်း | လက်ရှိ | ဆက်လုပ်သင့်သည့် လမ်း |
| --- | --- | --- |
| Queue | Library songs + local ad-hoc tasks ကို `QueueController` တစ်ခုတည်းက serial run | Local tasks ကိုလည်း SQLite `tasks` table ထဲ persist လုပ်ပြီး restart ပြီးနောက် ပြန်ဆက်နိုင်အောင် လုပ်ပါ |
| Worker | Song တစ်ပုဒ်လျှင် worker တစ်ခုဆောက် | Model ကို worker တစ်ခုတည်းမှာ cache လုပ်ပြီး batch queue ကို ဆက်တိုက် process လုပ်နိုင်တဲ့ long-lived worker သို့ တဖြည်းဖြည်း ရွှေ့ပါ |
| UI | `MainWindow` ထဲမှာ player/chord/queue state များစွာ | Playback controller နဲ့ queue view model ကို ခွဲထုတ်ပါ |
| Lyrics | `SongSheetWindow` က HTML render + timing | Rich text rendering ကို `FitLyricsView` နဲ့ ခွဲထားပြီး (ပြီးဆင်း) timing/highlight logic ကို သီးခြား presenter ထဲ ရွှေ့ပါ |
| Streaming | WiFi Stream tab (default ON, QR, IP/port/protocol) | `stream.py` HTTP+SSE JSON state server; `android_client_app/` Kotlin client scan/connect လုပ်ပြီး lyrics/chords realtime ပြတယ် |
| Support / GPU Pack | Support tab runtime status + one-button download/checksum verify; base AppImage က CPU-only | Pack ZIP build/update နည်းကို [10_support_gpu_pack.md](10_support_gpu_pack.md) မှာ ကြည့်ပါ |
| Audio output | Shared `StreamingMixer` + `AudioEngine` dual `QAudioSink` outputs | Per-device gain/mute/stems; future hardware input channels + recording bus |
| Mixer | Pre-mixed vocal/rhythm WAV 4 modes | `engine/mix.py` mix graph + streaming `AudioMixerPlayer` ကို ထည့်ပါ |
