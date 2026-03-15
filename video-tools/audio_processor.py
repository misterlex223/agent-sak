"""
音訊處理模組
使用 FFmpeg 進行音訊分離與處理
"""

import os
import subprocess
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class AudioExtractor:
    """音訊提取器，使用 FFmpeg 從影片中提取音訊"""
    
    def __init__(self, ffmpeg_path: Optional[str] = None):
        """
        初始化音訊提取器
        
        Args:
            ffmpeg_path: FFmpeg 執行檔路徑，若為 None 則使用系統 PATH 中的 ffmpeg
        """
        self.ffmpeg_path = ffmpeg_path or "ffmpeg"
        self._verify_ffmpeg()
    
    def _verify_ffmpeg(self) -> None:
        """驗證 FFmpeg 是否可用"""
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-version"],
                capture_output=True,
                text=True,
                check=True
            )
            logger.debug(f"FFmpeg 版本：{result.stdout.splitlines()[0]}")
        except FileNotFoundError:
            raise RuntimeError(
                "FFmpeg 未找到！請安裝 FFmpeg 或於配置文件中指定 ffmpeg.path"
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"FFmpeg 執行失敗：{e.stderr}")
    
    def extract_audio(
        self,
        video_path: str,
        output_path: str,
        sample_rate: int = 16000,
        audio_format: str = "wav"
    ) -> str:
        """
        從影片中提取音訊
        
        Args:
            video_path: 輸入影片路徑
            output_path: 輸出音訊路徑（不含副檔名）
            sample_rate: 採樣率，預設 16000Hz（Aliyun 語音辨識建議值）
            audio_format: 音訊格式，預設 wav
            
        Returns:
            輸出的音訊檔案路徑
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"影片檔案不存在：{video_path}")
        
        # 確保輸出目錄存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
            logger.debug(f"建立目錄：{output_dir}")
        
        # 添加副檔名
        if not output_path.endswith(f".{audio_format}"):
            output_path = f"{output_path}.{audio_format}"
        
        # 構建 FFmpeg 命令
        # -vn: 不要影片
        # -acodec pcm_s16le: 16-bit PCM 編碼（wav 格式）
        # -ar: 採樣率
        # -ac: 單聲道（語音辨識通常使用單聲道）
        cmd = [
            self.ffmpeg_path,
            "-i", video_path,
            "-vn",  # 不要影片
            "-acodec", "pcm_s16le",
            "-ar", str(sample_rate),
            "-ac", "1",  # 單聲道
            "-y",  # 覆蓋已存在的檔案
            output_path
        ]
        
        logger.info(f"正在提取音訊：{os.path.basename(video_path)}")
        logger.debug(f"FFmpeg 命令：{' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            logger.info(f"音訊提取完成：{output_path}")
            return output_path
            
        except subprocess.CalledProcessError as e:
            logger.error(f"音訊提取失敗：{e.stderr}")
            raise RuntimeError(f"FFmpeg 執行失敗：{e.stderr}")
    
    def get_video_duration(self, video_path: str) -> float:
        """
        取得影片時長（秒）
        
        Args:
            video_path: 影片路徑
            
        Returns:
            影片時長（秒）
        """
        cmd = [
            self.ffmpeg_path,
            "-i", video_path,
            "-f", "null",
            "-"
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
            )
            # FFmpeg 將時長資訊輸出到 stderr
            for line in result.stderr.splitlines():
                if "Duration" in line:
                    # 解析格式：Duration: 00:01:30.50, start: ...
                    duration_str = line.split("Duration:")[1].split(",")[0].strip()
                    return self._parse_duration(duration_str)
        except Exception as e:
            logger.warning(f"無法取得影片時長：{e}")
        
        return 0.0
    
    def _parse_duration(self, duration_str: str) -> float:
        """
        解析時長字串為秒數
        
        Args:
            duration_str: 時長字串，格式為 "HH:MM:SS.mmm"
            
        Returns:
            時長（秒）
        """
        try:
            parts = duration_str.split(":")
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = float(parts[2])
            return hours * 3600 + minutes * 60 + seconds
        except (ValueError, IndexError):
            return 0.0
    
    def cut_video(
        self,
        video_path: str,
        output_path: str,
        start_time: float,
        end_time: float,
        reencode: bool = False
    ) -> str:
        """
        剪輯影片片段
        
        Args:
            video_path: 輸入影片路徑
            output_path: 輸出影片路徑
            start_time: 開始時間（秒）
            end_time: 結束時間（秒）
            reencode: 是否重新編碼，預設 False（快速剪輯）
            
        Returns:
            輸出的影片路徑
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"影片檔案不存在：{video_path}")
        
        # 確保輸出目錄存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        duration = end_time - start_time
        if duration <= 0:
            raise ValueError(f"無效的時間範圍：{start_time} - {end_time}")
        
        # 構建 FFmpeg 命令
        if reencode:
            # 重新編碼模式 - 品質較好，適用於所有剪輯點
            cmd = [
                self.ffmpeg_path,
                "-ss", str(start_time),
                "-t", str(duration),
                "-i", video_path,
                "-c:v", "libx264",
                "-c:a", "aac",
                "-y",
                output_path
            ]
        else:
            # 快速剪輯模式 - 不重新編碼，剪輯點需接近關鍵影格
            # -ss 放在 -i 之前可以快速定位
            cmd = [
                self.ffmpeg_path,
                "-ss", str(start_time),
                "-t", str(duration),
                "-i", video_path,
                "-c", "copy",  # 直接複製串流，不重新編碼
                "-y",
                output_path
            ]
        
        logger.debug(f"剪輯影片：{start_time:.3f}s - {end_time:.3f}s")
        logger.debug(f"FFmpeg 命令：{' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            logger.info(f"影片剪輯完成：{output_path}")
            return output_path
            
        except subprocess.CalledProcessError as e:
            logger.error(f"影片剪輯失敗：{e.stderr}")
            raise RuntimeError(f"FFmpeg 執行失敗：{e.stderr}")
    
    def merge_videos(
        self,
        video_paths: list,
        output_path: str,
        reencode: bool = False
    ) -> str:
        """
        合併多個影片片段
        
        Args:
            video_paths: 輸入影片路徑列表
            output_path: 輸出影片路徑
            reencode: 是否重新編碼
            
        Returns:
            輸出的影片路徑
        """
        if not video_paths:
            raise ValueError("未提供影片路徑")
        
        if len(video_paths) == 1:
            # 只有一個檔案，直接複製
            import shutil
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir)
            shutil.copy(video_paths[0], output_path)
            return output_path
        
        # 確保輸出目錄存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # 建立臨時檔案列表
        import tempfile
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.txt',
            delete=False
        ) as f:
            list_file = f.name
            for path in video_paths:
                if os.path.exists(path):
                    # 使用絕對路徑並轉義單引號
                    abs_path = os.path.abspath(path)
                    escaped_path = abs_path.replace("'", "'\\''")
                    f.write(f"file '{escaped_path}'\n")
        
        try:
            if reencode:
                cmd = [
                    self.ffmpeg_path,
                    "-f", "concat",
                    "-safe", "0",
                    "-i", list_file,
                    "-c:v", "libx264",
                    "-c:a", "aac",
                    "-y",
                    output_path
                ]
            else:
                cmd = [
                    self.ffmpeg_path,
                    "-f", "concat",
                    "-safe", "0",
                    "-i", list_file,
                    "-c", "copy",
                    "-y",
                    output_path
                ]
            
            logger.info(f"正在合併 {len(video_paths)} 個影片片段")
            logger.debug(f"FFmpeg 命令：{' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )
            logger.info(f"影片合併完成：{output_path}")
            return output_path
            
        except subprocess.CalledProcessError as e:
            logger.error(f"影片合併失敗：{e.stderr}")
            raise RuntimeError(f"FFmpeg 執行失敗：{e.stderr}")
        finally:
            # 清理臨時檔案
            if os.path.exists(list_file):
                os.remove(list_file)
