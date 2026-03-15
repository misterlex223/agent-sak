"""
Aliyun 語音辨識模組
使用 Aliyun 智能語音交互服務 (NLS) 進行語音轉文字
"""

import os
import json
import time
import logging
import uuid
import hmac
import hashlib
import base64
import websocket
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class SpeechTranscriber:
    """Aliyun 語音轉寫器"""
    
    def __init__(
        self,
        access_key_id: str,
        access_key_secret: str,
        region_id: str = "cn-shanghai",
        language: str = "zh-TW",
        model: str = "universal",
        enable_timestamp: bool = True
    ):
        """
        初始化語音轉寫器
        
        Args:
            access_key_id: Aliyun AccessKey ID
            access_key_secret: Aliyun AccessKey Secret
            region_id: 區域 ID
            language: 辨識語言 (zh-CN, zh-TW, en-US, ja-JP 等)
            model: 語音模型 (universal, 8k, 16k)
            enable_timestamp: 是否啟用時間戳記
        """
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.region_id = region_id
        self.language = language
        self.model = model
        self.enable_timestamp = enable_timestamp
        
        # API 端點
        self.host = f"nls-gateway.{region_id}.aliyuncs.com"
        self.ws_host = f"wss://{self.host}/ws/v1"
        
        # 任務狀態
        self.task_id = None
        self.result = []
        self.is_finished = False
    
    def _generate_token(self) -> str:
        """
        生成 Aliyun 簽名 Token
        
        Returns:
            簽名後的 Token 字串
        """
        # 簡化版 Token 生成（實際生產環境建議使用 STS）
        # 這裡使用 AccessKey 直接簽名
        timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        
        # 簽名字串
        sign_str = f"{self.access_key_id}:{timestamp}"
        signature = hmac.new(
            self.access_key_secret.encode('utf-8'),
            sign_str.encode('utf-8'),
            hashlib.sha1
        ).digest()
        signature_b64 = base64.b64encode(signature).decode('utf-8')
        
        return f"{self.access_key_id}:{timestamp}:{signature_b64}"
    
    def _get_token_simple(self) -> str:
        """
        取得簡化版 Token（使用 AccessKey）
        
        Returns:
            Token 字串
        """
        # 對於測試用途，直接使用 AccessKey ID 作為識別
        # 實際生產環境應使用正式的 Token 生成機制
        return self.access_key_id
    
    def transcribe(self, audio_path: str, callback: Optional[callable] = None) -> List[Dict]:
        """
        執行語音轉寫
        
        Args:
            audio_path: 音訊檔案路徑
            callback: 進度回調函數，接收 (status, message) 參數
            
        Returns:
            轉寫結果列表，每個元素包含：
            - text: 文字內容
            - begin_time: 開始時間（毫秒）
            - end_time: 結束時間（毫秒）
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"音訊檔案不存在：{audio_path}")
        
        self.task_id = str(uuid.uuid4())
        self.result = []
        self.is_finished = False
        
        if callback:
            callback("start", f"開始轉寫任務：{self.task_id}")
        
        logger.info(f"開始語音轉寫：{os.path.basename(audio_path)}")
        logger.debug(f"任務 ID: {self.task_id}")
        
        try:
            # 使用 WebSocket 進行即時轉寫
            self._transcribe_websocket(audio_path, callback)
            
            if callback:
                callback("complete", f"轉寫完成，共 {len(self.result)} 個片段")
            
            logger.info(f"轉寫完成，共 {len(self.result)} 個片段")
            return self.result
            
        except Exception as e:
            logger.error(f"轉寫失敗：{e}")
            if callback:
                callback("error", str(e))
            raise
    
    def _transcribe_websocket(self, audio_path: str, callback: Optional[callable] = None) -> None:
        """
        透過 WebSocket 進行語音轉寫
        
        Args:
            audio_path: 音訊檔案路徑
            callback: 進度回調函數
        """
        # 構建 WebSocket URL
        # 使用簡化的認證方式
        token = self._get_token_simple()
        
        # 建立 WebSocket 連線
        ws_url = (
            f"{self.ws_host}"
            f"?task_id={self.task_id}"
            f"&appkey={token}"
            f"&format=wav"
            f"&sample_rate=16000"
            f"&enable_intermediate_result=false"
            f"&enable_punctuation_prediction=true"
            f"&enable_inverse_text_normalization=true"
        )
        
        logger.debug(f"WebSocket URL: {ws_url}")
        
        # 讀取音訊檔案
        with open(audio_path, 'rb') as f:
            audio_data = f.read()
        
        # WebSocket 回調
        def on_message(ws, message):
            """接收訊息回調"""
            try:
                data = json.loads(message)
                logger.debug(f"收到訊息：{data}")
                
                header = data.get("header", {})
                name = header.get("name")
                
                if name == "TranscriptionStarted":
                    if callback:
                        callback("processing", "已開始辨識")
                
                elif name == "SentenceEnd":
                    # 一句話辨識完成
                    payload = data.get("payload", {})
                    result = {
                        "text": payload.get("result", ""),
                        "begin_time": payload.get("begin_time", 0),
                        "end_time": payload.get("end_time", 0)
                    }
                    if result["text"]:
                        self.result.append(result)
                        logger.debug(f"辨識結果：{result['text']}")
                
                elif name == "TranscriptionCompleted":
                    self.is_finished = True
                    logger.info("轉寫任務完成")
                
                elif name == "TaskFailed":
                    raise RuntimeError(f"任務失敗：{data.get('payload', {}).get('status_text', 'Unknown error')}")
                    
            except json.JSONDecodeError as e:
                logger.error(f"JSON 解析錯誤：{e}")
            except Exception as e:
                logger.error(f"處理訊息錯誤：{e}")
        
        def on_error(ws, error):
            """錯誤回調"""
            logger.error(f"WebSocket 錯誤：{error}")
        
        def on_close(ws, close_status_code, close_msg):
            """連線關閉回調"""
            logger.debug(f"WebSocket 連線關閉：{close_status_code} - {close_msg}")
        
        def on_open(ws):
            """連線開啟回調"""
            logger.debug("WebSocket 連線已建立")
            
            # 發送開始轉寫指令
            start_message = {
                "header": {
                    "message_id": str(uuid.uuid4()),
                    "task_id": self.task_id,
                    "namespace": "SpeechTranscriber",
                    "name": "StartTranscription"
                },
                "payload": {
                    "format": "wav",
                    "sample_rate": 16000,
                    "enable_intermediate_result": False,
                    "enable_punctuation_prediction": True,
                    "enable_inverse_text_normalization": True
                }
            }
            ws.send(json.dumps(start_message))
            logger.debug("已發送開始轉寫指令")
            
            # 發送音訊資料（分塊發送）
            chunk_size = 3200  # 每次發送約 100ms 的音訊資料
            for i in range(0, len(audio_data), chunk_size):
                chunk = audio_data[i:i + chunk_size]
                ws.send(chunk, opcode=websocket.ABNF.OPCODE_BINARY)
                # 模擬即時傳輸的延遲
                time.sleep(0.05)
            
            # 發送結束指令
            end_message = {
                "header": {
                    "message_id": str(uuid.uuid4()),
                    "task_id": self.task_id,
                    "namespace": "SpeechTranscriber",
                    "name": "StopTranscription"
                }
            }
            ws.send(json.dumps(end_message))
            logger.debug("已發送停止轉寫指令")
        
        # 建立 WebSocket 連線
        logger.info("正在連接 Aliyun 語音服務...")
        ws = websocket.WebSocketApp(
            ws_url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )
        
        # 執行 WebSocket（阻塞直到連線結束）
        ws.run_forever(ping_interval=30, ping_timeout=10)
        
        if not self.is_finished:
            logger.warning("任務未完成即斷線，使用已取得的結果")
    
    def transcribe_polling(
        self,
        audio_path: str,
        callback: Optional[callable] = None
    ) -> List[Dict]:
        """
        使用輪詢方式進行語音轉寫（備用方案）
        
        此方法使用 HTTP API 進行轉寫，適用於 WebSocket 不可用的情況
        
        Args:
            audio_path: 音訊檔案路徑
            callback: 進度回調函數
            
        Returns:
            轉寫結果列表
        """
        import requests
        
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"音訊檔案不存在：{audio_path}")
        
        self.task_id = str(uuid.uuid4())
        self.result = []
        
        if callback:
            callback("start", f"開始轉寫任務：{self.task_id}")
        
        logger.info(f"開始語音轉寫（輪詢模式）：{os.path.basename(audio_path)}")
        
        # 注意：此處需要實作完整的 HTTP API 呼叫
        # 由於 Aliyun API 較複雜，建議優先使用 WebSocket 方式
        raise NotImplementedError(
            "輪詢模式尚未實作，請使用 WebSocket 模式或檢查網路連線"
        )
    
    def format_timestamp(self, ms: int) -> str:
        """
        將毫秒時間轉換為可讀格式
        
        Args:
            ms: 毫秒數
            
        Returns:
            格式化的時間字串 (HH:MM:SS.mmm)
        """
        total_seconds = ms / 1000
        hours = int(total_seconds // 3600)
        minutes = int((total_seconds % 3600) // 60)
        seconds = total_seconds % 60
        milliseconds = ms % 1000
        
        return f"{hours:02d}:{minutes:02d}:{seconds:06.3f}"
    
    def save_transcript(self, output_path: str, results: Optional[List[Dict]] = None) -> str:
        """
        儲存轉寫結果為文字稿
        
        Args:
            output_path: 輸出檔案路徑
            results: 轉寫結果，若為 None 則使用 self.result
            
        Returns:
            輸出的檔案路徑
        """
        if results is None:
            results = self.result
        
        # 確保輸出目錄存在
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("# 語音轉寫文字稿\n")
            f.write("# 格式：[開始時間 - 結束時間] 文字內容\n")
            f.write("# 時間格式：時：分：秒。毫秒\n")
            f.write("#\n")
            f.write(f"# 生成時間：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"# 任務 ID: {self.task_id}\n")
            f.write("#\n\n")
            
            for i, item in enumerate(results, 1):
                start = self.format_timestamp(item["begin_time"])
                end = self.format_timestamp(item["end_time"])
                text = item["text"]
                f.write(f"[{start} - {end}] {text}\n")
        
        logger.info(f"文字稿已儲存：{output_path}")
        return output_path
    
    def load_transcript(self, input_path: str) -> List[Dict]:
        """
        載入並解析已編輯的文字稿
        
        Args:
            input_path: 文字稿檔案路徑
            
        Returns:
            解析後的片段列表，每個元素包含：
            - text: 文字內容
            - begin_time: 開始時間（秒）
            - end_time: 結束時間（秒）
        """
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"文字稿檔案不存在：{input_path}")
        
        segments = []
        
        with open(input_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                
                # 跳過註解和空行
                if not line or line.startswith('#'):
                    continue
                
                # 解析格式：[HH:MM:SS.mmm - HH:MM:SS.mmm] 文字內容
                import re
                pattern = r'\[(\d{2}:\d{2}:\d{2}\.\d{3})\s*-\s*(\d{2}:\d{2}:\d{2}\.\d{3})\]\s*(.+)'
                match = re.match(pattern, line)
                
                if match:
                    start_str, end_str, text = match.groups()
                    segments.append({
                        "text": text.strip(),
                        "begin_time": self._parse_timestamp(start_str),
                        "end_time": self._parse_timestamp(end_str)
                    })
                else:
                    logger.warning(f"無法解析的行：{line}")
        
        logger.info(f"已載入 {len(segments)} 個片段")
        return segments
    
    def _parse_timestamp(self, timestamp_str: str) -> float:
        """
        解析時間字串為秒數
        
        Args:
            timestamp_str: 時間字串 (HH:MM:SS.mmm)
            
        Returns:
            秒數
        """
        try:
            parts = timestamp_str.split(':')
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = float(parts[2])
            return hours * 3600 + minutes * 60 + seconds
        except (ValueError, IndexError) as e:
            raise ValueError(f"無效的時間格式：{timestamp_str}") from e
