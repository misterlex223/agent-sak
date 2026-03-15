#!/usr/bin/env python3
"""
影片粗剪工具 - 主程式

使用 Aliyun 智能語音交互服務，將影片語音轉為帶時間標記的文字稿，
並根據編輯後的文字稿自動剪輯影片。

使用方式:
    python video_editor.py transcribe <video_file>     # 語音轉寫
    python video_editor.py cut <video_file> <transcript_file>  # 剪輯影片
    python video_editor.py all <video_file>            # 完整流程
"""

import os
import sys
import yaml
import logging
import argparse
from datetime import datetime
from typing import Optional, List, Dict

from audio_processor import AudioExtractor
from speech_recognizer import SpeechTranscriber


class Config:
    """配置文件管理器"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路徑
        """
        self.config_path = config_path
        self.config = self._load_config()
    
    def _load_config(self) -> dict:
        """載入配置文件"""
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(
                f"配置文件不存在：{self.config_path}\n"
                f"請複製 config.yaml.example 並進行配置"
            )
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    
    @property
    def aliyun(self) -> dict:
        return self.config.get('aliyun', {})
    
    @property
    def speech(self) -> dict:
        return self.config.get('speech', {})
    
    @property
    def workflow(self) -> dict:
        return self.config.get('workflow', {})
    
    @property
    def ffmpeg(self) -> dict:
        return self.config.get('ffmpeg', {})
    
    @property
    def logging_config(self) -> dict:
        return self.config.get('logging', {})


class VideoEditor:
    """影片剪輯器主類別"""
    
    def __init__(self, config: Config):
        """
        初始化影片剪輯器
        
        Args:
            config: 配置物件
        """
        self.config = config
        
        # 初始化音訊處理器
        ffmpeg_path = config.ffmpeg.get('path') or None
        if ffmpeg_path and not ffmpeg_path.strip():
            ffmpeg_path = None
        self.audio_extractor = AudioExtractor(ffmpeg_path)
        
        # 初始化語音轉寫器
        aliyun_cfg = config.aliyun
        speech_cfg = config.speech
        
        self.transcriber = SpeechTranscriber(
            access_key_id=aliyun_cfg.get('access_key_id', ''),
            access_key_secret=aliyun_cfg.get('access_key_secret', ''),
            region_id=aliyun_cfg.get('region_id', 'cn-shanghai'),
            language=speech_cfg.get('language', 'zh-TW'),
            model=speech_cfg.get('model', 'universal'),
            enable_timestamp=speech_cfg.get('enable_timestamp', True)
        )
        
        # 工作目錄
        self.work_dir = config.workflow.get('work_dir', './work')
        self.output_dir = config.workflow.get('output_dir', './output')
        self.temp_dir = config.workflow.get('temp_dir', './temp')
        
        # 確保目錄存在
        self._ensure_directories()
    
    def _ensure_directories(self) -> None:
        """確保工作目錄存在"""
        for dir_path in [self.work_dir, self.output_dir, self.temp_dir]:
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)
                logging.debug(f"建立目錄：{dir_path}")
    
    def _progress_callback(self, status: str, message: str) -> None:
        """進度回調"""
        logging.info(f"[{status}] {message}")
    
    def transcribe(self, video_path: str) -> str:
        """
        語音轉寫工作流程
        
        Args:
            video_path: 影片檔案路徑
            
        Returns:
            輸出的文字稿路徑
        """
        logging.info("=" * 50)
        logging.info("開始語音轉寫流程")
        logging.info("=" * 50)
        
        # 取得影片檔名（不含副檔名）
        video_basename = os.path.splitext(os.path.basename(video_path))[0]
        
        # 步驟 1: 提取音訊
        logging.info("步驟 1/3: 提取音訊")
        audio_output = os.path.join(
            self.temp_dir,
            f"{video_basename}_audio"
        )
        audio_path = self.audio_extractor.extract_audio(
            video_path=video_path,
            output_path=audio_output,
            sample_rate=self.config.workflow.get('audio_sample_rate', 16000),
            audio_format=self.config.workflow.get('audio_format', 'wav')
        )
        
        # 步驟 2: 語音辨識
        logging.info("步驟 2/3: 語音辨識")
        results = self.transcriber.transcribe(
            audio_path=audio_path,
            callback=self._progress_callback
        )
        
        # 步驟 3: 儲存文字稿
        logging.info("步驟 3/3: 儲存文字稿")
        transcript_path = os.path.join(
            self.output_dir,
            f"{video_basename}_transcript.txt"
        )
        self.transcriber.save_transcript(transcript_path, results)
        
        # 清理臨時檔案（可選）
        # if os.path.exists(audio_path):
        #     os.remove(audio_path)
        
        logging.info("=" * 50)
        logging.info(f"轉寫完成！文字稿：{transcript_path}")
        logging.info("=" * 50)
        logging.info("")
        logging.info("請編輯文字稿，保留時間標記格式：")
        logging.info("  [00:00:01.500 - 00:00:05.200] 內容")
        logging.info("")
        logging.info("完成後執行剪輯命令：")
        logging.info(f"  python {sys.argv[0]} cut {video_path} {transcript_path}")
        logging.info("")
        
        return transcript_path
    
    def _get_unique_output_path(self, base_name: str, extension: str = ".mp4") -> str:
        """
        生成不重複的輸出檔案路徑
        
        Args:
            base_name: 基礎檔名（不含流水號）
            extension: 副檔名
            
        Returns:
            不重複的檔案路徑
        """
        sequence = 1
        while True:
            output_path = os.path.join(
                self.output_dir,
                f"{base_name}-{sequence:02d}{extension}"
            )
            if not os.path.exists(output_path):
                return output_path
            sequence += 1
            if sequence > 99:
                raise RuntimeError(f"無法生成不重複的檔案名稱，已超過 99 個檔案")
    
    def cut(self, video_path: str, transcript_path: str) -> List[str]:
        """
        剪輯影片工作流程

        Args:
            video_path: 影片檔案路徑
            transcript_path: 已編輯的文字稿路徑

        Returns:
            輸出的影片路徑列表
        """
        logging.info("=" * 50)
        logging.info("開始影片剪輯流程")
        logging.info("=" * 50)

        # 取得文字稿檔名（不含副檔名）作為輸出檔名基礎
        transcript_basename = os.path.splitext(os.path.basename(transcript_path))[0]

        # 步驟 1: 載入並解析文字稿
        logging.info("步驟 1/2: 解析文字稿")
        segments = self.transcriber.load_transcript(transcript_path)

        if not segments:
            raise ValueError("文字稿中沒有有效的片段")

        logging.info(f"找到 {len(segments)} 個片段")

        # 步驟 2: 剪輯影片
        logging.info("步驟 2/2: 剪輯影片")
        reencode = self.config.ffmpeg.get('reencode', False)
        output_paths = []

        # 合併相鄰或重疊的片段
        merged_segments = self._merge_adjacent_segments(segments)
        logging.info(f"合併後共 {len(merged_segments)} 個片段")

        for i, segment in enumerate(merged_segments, 1):
            logging.info(f"剪輯片段 {i}/{len(merged_segments)}: "
                        f"{segment['begin_time']:.3f}s - {segment['end_time']:.3f}s")
            
            # 生成不重複的輸出路徑
            output_path = self._get_unique_output_path(transcript_basename)
            
            cut_path = self.audio_extractor.cut_video(
                video_path=video_path,
                output_path=output_path,
                start_time=segment['begin_time'],
                end_time=segment['end_time'],
                reencode=reencode
            )
            output_paths.append(cut_path)
        
        logging.info("=" * 50)
        logging.info(f"剪輯完成！共輸出 {len(output_paths)} 個影片")
        logging.info("輸出位置：")
        for path in output_paths:
            logging.info(f"  - {path}")
        logging.info("=" * 50)
        logging.info("")
        logging.info("輸出檔名規則：{文字稿檔名}-{流水號}.mp4")
        logging.info("若檔案已存在，自動遞增流水號 (01-99)")
        logging.info("=" * 50)

        return output_paths
    
    def _merge_adjacent_segments(
        self,
        segments: List[Dict],
        gap_threshold: float = 0.5
    ) -> List[Dict]:
        """
        合併相鄰或重疊的片段
        
        Args:
            segments: 片段列表
            gap_threshold: 片段間隔閾值（秒），小於此值則合併
            
        Returns:
            合併後的片段列表
        """
        if not segments:
            return []
        
        # 依開始時間排序
        sorted_segments = sorted(segments, key=lambda x: x['begin_time'])
        
        merged = []
        current = sorted_segments[0].copy()
        current_text = current['text']
        
        for i in range(1, len(sorted_segments)):
            next_seg = sorted_segments[i]
            gap = next_seg['begin_time'] - current['end_time']
            
            if gap <= gap_threshold:
                # 合併片段
                current['end_time'] = max(current['end_time'], next_seg['end_time'])
                current_text += " " + next_seg['text']
                current['text'] = current_text
            else:
                # 儲存當前片段，開始新的片段
                merged.append(current)
                current = next_seg.copy()
                current_text = current['text']
        
        # 加入最後一個片段
        merged.append(current)
        
        return merged
    
    def all(self, video_path: str) -> None:
        """
        完整工作流程（轉錄 + 等待編輯 + 剪輯）
        
        Args:
            video_path: 影片檔案路徑
        """
        # 步驟 1: 轉錄
        transcript_path = self.transcribe(video_path)
        
        # 步驟 2: 等待用戶編輯
        logging.info("")
        logging.info("=" * 50)
        logging.info("請編輯文字稿後繼續")
        logging.info("=" * 50)
        logging.info(f"文字稿位置：{transcript_path}")
        logging.info("")
        logging.info("編輯規則：")
        logging.info("  1. 保留時間標記格式 [HH:MM:SS.mmm - HH:MM:SS.mmm]")
        logging.info("  2. 可修改、刪除或重新排列文字內容")
        logging.info("  3. 時間標記決定剪輯的片段範圍")
        logging.info("")
        
        try:
            input("按 Enter 繼續進行剪輯...")
        except KeyboardInterrupt:
            logging.info("\n已取消操作")
            return
        
        # 步驟 3: 剪輯
        self.cut(video_path, transcript_path)


def setup_logging(config: Config) -> None:
    """設定日誌"""
    log_cfg = config.logging_config
    
    log_level = getattr(logging, log_cfg.get('level', 'INFO').upper())
    log_file = log_cfg.get('file', './video-editor.log')
    
    # 確保日誌目錄存在
    log_dir = os.path.dirname(log_file)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 設定日誌格式
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )


def main():
    """主函數"""
    parser = argparse.ArgumentParser(
        description='影片粗剪工具 - 使用 Aliyun 語音辨識進行自動剪輯',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用範例:
  # 語音轉寫（生成文字稿）
  python video_editor.py transcribe input.mp4
  
  # 剪輯影片（使用已編輯的文字稿）
  python video_editor.py cut input.mp4 transcript.txt
  
  # 完整流程（轉錄 + 等待編輯 + 剪輯）
  python video_editor.py all input.mp4

配置文件:
  請確保 config.yaml 已正確配置 Aliyun 憑證
        """
    )
    
    parser.add_argument(
        'command',
        choices=['transcribe', 'cut', 'all'],
        help='執行命令：transcribe (轉錄), cut (剪輯), all (完整流程)'
    )
    
    parser.add_argument(
        'video',
        help='輸入影片路徑'
    )
    
    parser.add_argument(
        'transcript',
        nargs='?',
        help='文字稿路徑（僅 cut 命令需要）'
    )
    
    parser.add_argument(
        '-c', '--config',
        default='config.yaml',
        help='配置文件路徑 (預設：config.yaml)'
    )
    
    args = parser.parse_args()
    
    # 載入配置
    try:
        config = Config(args.config)
    except FileNotFoundError as e:
        print(f"錯誤：{e}", file=sys.stderr)
        sys.exit(1)
    
    # 設定日誌
    setup_logging(config)
    
    # 驗證必要參數
    if args.command == 'cut' and not args.transcript:
        print("錯誤：cut 命令需要提供文字稿路徑", file=sys.stderr)
        print(f"用法：python {sys.argv[0]} cut <video> <transcript>", file=sys.stderr)
        sys.exit(1)
    
    # 驗證檔案存在
    if not os.path.exists(args.video):
        print(f"錯誤：影片檔案不存在：{args.video}", file=sys.stderr)
        sys.exit(1)
    
    if args.transcript and not os.path.exists(args.transcript):
        print(f"錯誤：文字稿檔案不存在：{args.transcript}", file=sys.stderr)
        sys.exit(1)
    
    # 執行命令
    try:
        editor = VideoEditor(config)
        
        if args.command == 'transcribe':
            editor.transcribe(args.video)
        elif args.command == 'cut':
            editor.cut(args.video, args.transcript)
        elif args.command == 'all':
            editor.all(args.video)
            
    except KeyboardInterrupt:
        logging.info("\n已取消操作")
        sys.exit(0)
    except Exception as e:
        logging.error(f"執行失敗：{e}")
        logging.debug("詳細錯誤資訊請查看日誌檔案", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
