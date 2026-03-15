# 影片粗剪工具

使用 Aliyun 智能語音交互服務，將影片語音轉為帶時間標記的文字稿，並根據編輯後的文字稿自動剪輯影片。

## 快速開始

```bash
# 1. 安裝依賴
pip install -r requirements.txt

# 2. 配置 Aliyun 帳號
cp config.yaml.example config.yaml
# 編輯 config.yaml，填寫 AccessKey

# 3. 執行轉錄
python video_editor.py transcribe input.mp4

# 4. 編輯文字稿後剪輯
python video_editor.py cut input.mp4 output/input_transcript.txt
```

## 功能特色

1. **音訊分離** - 使用 FFmpeg 從影片中提取音訊
2. **語音辨識** - 透過 Aliyun IS 將語音轉為文字，並保留時間戳記
3. **文字稿編輯** - 生成帶時間標記的文字稿供用戶編輯
4. **自動剪輯** - 根據編輯後的時間標記截取影片片段
5. **智能合併** - 相鄰或重疊的片段自動合併
6. **不重複檔名** - 輸出檔名自動檢查，避免覆蓋既有檔案

## 系統需求

### 必要軟體
- **Python 3.8+**
- **FFmpeg** - [下載連結](https://ffmpeg.org/download.html)
  - Windows: 下載後將 `bin` 目錄加入系統 PATH
  - Linux: `sudo apt install ffmpeg` 或 `sudo yum install ffmpeg`
  - Mac: `brew install ffmpeg`

### Aliyun 資源需求

1. **Aliyun 帳號** - [註冊連結](https://www.aliyun.com/)
2. **AccessKey** - 於 RAM 訪問控制中建立
3. **智能語音交互服務** - 需於控制台開通
   - 服務連結：https://nls-portal.console.aliyun.com/
   - 首次使用可能有免費額度

## 安裝步驟

### 1. 安裝 Python 依賴

```bash
pip install -r requirements.txt
```

### 2. 配置 Aliyun 帳號

複製配置文件模板：

```bash
cp config.yaml.example config.yaml
```

編輯 `config.yaml`，填寫您的 Aliyun 憑證：

```yaml
aliyun:
  access_key_id: "您的 AccessKey ID"
  access_key_secret: "您的 AccessKey Secret"
  region_id: "cn-shanghai"
```

### 3. 確認 FFmpeg 已安裝

```bash
ffmpeg -version
```

## 使用方式

### 基本工作流程

#### 步驟 1: 語音辨識（生成文字稿）

```bash
python video_editor.py transcribe input_video.mp4
```

此命令會：
1. 提取影片音訊
2. 上傳至 Aliyun 進行語音辨識
3. 生成帶時間標記的文字稿 `output/input_video_transcript.txt`

#### 步驟 2: 編輯文字稿

開啟生成的文字稿，格式如下：

```
[00:00:01.500 - 00:00:05.200] 這是第一段語音內容
[00:00:05.200 - 00:00:10.800] 這是第二段語音內容
[00:00:10.800 - 00:00:15.300] 這是第三段語音內容
```

**編輯規則：**
- 保留時間標記格式 `[HH:MM:SS.mmm - HH:MM:SS.mmm]`
- 可修改、刪除或重新排列文字內容
- 時間標記決定剪輯的片段範圍
- 可合併連續片段（相鄰或重疊的時間段會自動合併）

#### 步驟 3: 剪輯影片

```bash
python video_editor.py cut input_video.mp4 output/input_video_transcript.txt
```

此命令會：
1. 解析文字稿中的時間標記
2. 截取對應的影片片段
3. 輸出至 `output/` 目錄

### 一鍵完成全流程

```bash
python video_editor.py all input_video.mp4
```

此命令會執行完整流程：轉錄 → 等待用戶編輯 → 剪輯

## 輸出說明

### 文字稿格式

```
[00:00:01.500 - 00:00:05.200] 這是第一段語音內容
[00:00:05.200 - 00:00:10.800] 這是第二段語音內容
```

- 時間格式：`[時：分：秒。毫秒 - 時：分：秒。毫秒]`
- 每行一個語音片段
- 時間標記與文字內容以空格分隔

### 剪輯輸出

- 輸出檔名：`{文字稿檔名}-{流水號}.mp4`
- 流水號格式：兩位數字（01, 02, 03, ...）
- 若檔案已存在，自動遞增流水號直到找到不重複的名稱（最大 99）
- 範例：
  - 文字稿：`output/my_video_transcript.txt`
  - 輸出：`output/my_video_transcript-01.mp4`, `output/my_video_transcript-02.mp4`, ...
- 每個時間片段生成一個獨立檔案
- 若片段相鄰會自動合併

## 配置文件說明

詳細配置請參考 `config.yaml`：

| 配置項 | 說明 | 預設值 |
|--------|------|--------|
| `aliyun.access_key_id` | Aliyun AccessKey ID | 必填 |
| `aliyun.access_key_secret` | Aliyun AccessKey Secret | 必填 |
| `aliyun.region_id` | 服務區域 | cn-shanghai |
| `speech.language` | 辨識語言 | zh-TW |
| `speech.model` | 語音模型 | universal |
| `workflow.work_dir` | 工作目錄 | ./work |
| `workflow.output_dir` | 輸出目錄 | ./output |
| `workflow.temp_dir` | 臨時檔案目錄 | ./temp |
| `workflow.audio_sample_rate` | 音訊採樣率 | 16000 |
| `ffmpeg.path` | FFmpeg 路徑 | (自動偵測) |
| `ffmpeg.reencode` | 剪輯時重新編碼 | false |
| `logging.level` | 日誌級別 | INFO |
| `logging.file` | 日誌檔案路徑 | ./video-editor.log |

## 專案結構

```
video-tools/
├── video_editor.py        # 主程式入口
├── audio_processor.py     # 音訊處理模組 (FFmpeg)
├── speech_recognizer.py   # Aliyun 語音辨識模組
├── config.yaml            # 用戶配置文件
├── config.yaml.example    # 配置文件範本
├── requirements.txt       # Python 依賴
├── README.md              # 使用說明
├── work/                  # 工作目錄 (執行時建立)
├── output/                # 輸出目錄 (執行時建立)
│   ├── {name}_transcript.txt   # 轉錄文字稿
│   └── {name}-{NN}.mp4         # 剪輯後的影片
└── temp/                  # 臨時檔案目錄 (執行時建立)
    └── {name}_audio.wav        # 提取的音訊檔案
```

## 常見問題

### Q: 語音辨識失敗？
- 確認已開通智能語音交互服務
- 確認 AccessKey 正確
- 檢查網路連線
- 查看日誌檔案 `video-editor.log`

### Q: FFmpeg 找不到？
- 確認已安裝 FFmpeg
- 將 FFmpeg 加入系統 PATH
- 或於 `config.yaml` 中指定 `ffmpeg.path`

### Q: 剪輯後的影片無法播放？
- 嘗試在 `config.yaml` 中設定 `ffmpeg.reencode: true`
- 確認原始影片編碼格式

### Q: 輸出檔名已存在？
- 系統會自動遞增流水號 (01-99)
- 例如：`transcript-01.mp4`, `transcript-02.mp4`, ...

### Q: 如何調整語音辨識語言？
- 編輯 `config.yaml`，設定 `speech.language`
- 可選：`zh-CN` (簡體中文), `zh-TW` (繁體中文), `en-US` (英文), `ja-JP` (日文)

## 計費說明

Aliyun 智能語音交互服務依辨識時長計費，詳情請參考：
https://www.aliyun.com/price/product#/nls/detail

首次使用可能有免費額度，請參考官方公告。

## License

MIT License
