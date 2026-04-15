"""
FastAPI Web GUI for VHDX Compression Tool
Provides browser-based interface with same functionality as desktop GUI
"""

import asyncio
import json
import threading
import time
import webbrowser
from pathlib import Path
from typing import List, Dict, Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

from src.core.main import VHDXCompressionTool, VHDXFile, CompressionResult
from src.utils.config import ConfigManager, save_config, load_config, list_profiles, load_profile, create_profile, duplicate_profile, delete_profile


# Pydantic models for API
class ScanRequest(BaseModel):
    root_paths: Optional[List[str]] = None


class CompressRequest(BaseModel):
    dry_run: bool = False
    force: bool = False


class ConfigUpdateRequest(BaseModel):
    config: Dict[str, Any]


class ProfileRequest(BaseModel):
    name: str
    is_private: bool = False


class CreateProfileRequest(BaseModel):
    name: str
    description: str = ""
    is_private: bool = False
    source_config: Optional[Dict[str, Any]] = None


class DuplicateProfileRequest(BaseModel):
    source_name: str
    target_name: str
    source_private: bool = False
    target_private: bool = False


class FileInfo(BaseModel):
    path: str
    name: str
    size_bytes: int
    size_gb: float
    is_in_use: bool
    associated_vms: List[str]


class CompressResultInfo(BaseModel):
    file_path: str
    file_name: str
    success: bool
    size_before: int
    size_after: int
    space_saved_bytes: int
    space_saved_mb: float
    compression_ratio: float
    compression_method: str
    duration_seconds: float
    error_message: Optional[str]
    backup_created: bool


class WebSocketManager:
    """Manage WebSocket connections for real-time updates."""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    
    async def send_message(self, message: Dict[str, Any]):
        """Send message to all connected clients."""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps(message))
            except:
                disconnected.append(connection)
        
        # Remove disconnected clients
        for connection in disconnected:
            self.disconnect(connection)
    
    async def send_progress(self, current: int, total: int, message: str = ""):
        """Send progress update."""
        await self.send_message({
            "type": "progress",
            "current": current,
            "total": total,
            "message": message,
            "percentage": (current / total * 100) if total > 0 else 0
        })
    
    async def send_status(self, message: str):
        """Send status update."""
        await self.send_message({
            "type": "status",
            "message": message
        })
    
    async def send_log(self, level: str, message: str):
        """Send log message."""
        await self.send_message({
            "type": "log",
            "level": level,
            "message": message,
            "timestamp": time.time()
        })


class WebGUI:
    """FastAPI web GUI application."""
    
    def __init__(self, app: VHDXCompressionTool):
        self.app = app
        self.logger = app.logger
        
        # Configuration manager
        config_path = Path.cwd() / 'config' / 'settings.yaml'
        self.config_manager = ConfigManager(config_path)
        self.config_manager.load()
        
        # Update app config
        self.app.config = self.config_manager.config
        
        # WebSocket manager
        self.ws_manager = WebSocketManager()
        
        # Current operation state
        self.current_operation = None
        self.operation_lock = threading.Lock()
        
        # Data storage
        self.discovered_files: List[VHDXFile] = []
        self.compression_results: List[CompressionResult] = []
        
        # Create FastAPI app
        self.create_app()
        
        # Set up callbacks
        self.app.set_progress_callback(self.update_progress)
        self.app.set_status_callback(self.update_status)
    
    def create_app(self):
        """Create FastAPI application."""
        self.fastapi_app = FastAPI(
            title="VHDX Compression Tool",
            description="Web interface for VHDX file compression",
            version="2.0.0"
        )
        
        # Serve static files
        static_path = Path(__file__).parent / "static"
        if static_path.exists():
            self.fastapi_app.mount("/static", StaticFiles(directory=static_path), name="static")
        
        # Routes
        self.setup_routes()
    
    def setup_routes(self):
        """Setup API routes."""
        
        @self.fastapi_app.get("/", response_class=HTMLResponse)
        async def index():
            """Serve main HTML page."""
            return self.get_html_content()
        
        @self.fastapi_app.websocket("/ws")
        async def websocket_endpoint(websocket: WebSocket):
            """WebSocket endpoint for real-time updates."""
            await self.ws_manager.connect(websocket)
            try:
                while True:
                    # Keep connection alive
                    await websocket.receive_text()
            except WebSocketDisconnect:
                self.ws_manager.disconnect(websocket)
        
        @self.fastapi_app.get("/api/status")
        async def get_status():
            """Get current application status."""
            return {
                "operation_running": self.current_operation is not None,
                "discovered_files_count": len(self.discovered_files),
                "compression_results_count": len(self.compression_results),
                "current_operation": self.current_operation
            }
        
        @self.fastapi_app.get("/api/config")
        async def get_config():
            """Get current configuration."""
            return self.config_manager.config
        
        @self.fastapi_app.put("/api/config")
        async def update_config(request: ConfigUpdateRequest):
            """Update configuration."""
            try:
                self.config_manager.config = request.config
                self.config_manager.save()
                self.app.config = request.config
                return {"message": "Configuration updated successfully"}
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @self.fastapi_app.post("/api/scan")
        async def scan_files(request: ScanRequest, background_tasks: BackgroundTasks):
            """Scan for VHDX files."""
            if self.current_operation:
                raise HTTPException(status_code=409, detail="Another operation is running")
            
            background_tasks.add_task(self._scan_files_async, request.root_paths)
            return {"message": "Scan started"}
        
        @self.fastapi_app.post("/api/compress")
        async def compress_files(request: CompressRequest, background_tasks: BackgroundTasks):
            """Compress VHDX files."""
            if self.current_operation:
                raise HTTPException(status_code=409, detail="Another operation is running")
            
            if not self.discovered_files:
                raise HTTPException(status_code=400, detail="No files discovered. Scan first.")
            
            background_tasks.add_task(self._compress_files_async, request.dry_run)
            return {"message": "Compression started"}
        
        @self.fastapi_app.get("/api/files", response_model=List[FileInfo])
        async def get_discovered_files():
            """Get discovered VHDX files."""
            return [
                FileInfo(
                    path=str(file.path),
                    name=file.path.name,
                    size_bytes=file.size_bytes,
                    size_gb=file.size_gb,
                    is_in_use=file.is_in_use,
                    associated_vms=file.associated_vms
                )
                for file in self.discovered_files
            ]
        
        @self.fastapi_app.get("/api/results", response_model=List[CompressResultInfo])
        async def get_compression_results():
            """Get compression results."""
            return [
                CompressResultInfo(
                    file_path=str(result.file_path),
                    file_name=result.file_path.name,
                    success=result.success,
                    size_before=result.size_before,
                    size_after=result.size_after,
                    space_saved_bytes=result.space_saved_bytes,
                    space_saved_mb=result.space_saved_mb,
                    compression_ratio=result.compression_ratio,
                    compression_method=result.compression_method,
                    duration_seconds=result.duration_seconds,
                    error_message=result.error_message,
                    backup_created=result.backup_created
                )
                for result in self.compression_results
            ]
        
        @self.fastapi_app.get("/api/profiles")
        async def get_profiles():
            """Get all available profiles."""
            try:
                return list_profiles()
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.fastapi_app.post("/api/profiles/load")
        async def load_profile_endpoint(request: ProfileRequest):
            """Load a configuration profile."""
            try:
                profile_config = load_profile(request.name, request.is_private)
                self.config_manager.config = profile_config
                self.config_manager.save()
                self.app.config = profile_config
                return {"message": f"Profile '{request.name}' loaded successfully"}
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @self.fastapi_app.post("/api/profiles/create")
        async def create_profile_endpoint(request: CreateProfileRequest):
            """Create a new configuration profile."""
            try:
                source_config = request.source_config or self.config_manager.config
                profile_path = create_profile(request.name, source_config, request.is_private)
                return {"message": f"Profile '{request.name}' created successfully", "path": str(profile_path)}
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @self.fastapi_app.post("/api/profiles/duplicate")
        async def duplicate_profile_endpoint(request: DuplicateProfileRequest):
            """Duplicate an existing configuration profile."""
            try:
                profile_path = duplicate_profile(
                    request.source_name, 
                    request.target_name,
                    request.source_private,
                    request.target_private
                )
                return {"message": f"Profile '{request.target_name}' created successfully", "path": str(profile_path)}
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @self.fastapi_app.delete("/api/profiles/{profile_name}")
        async def delete_profile_endpoint(profile_name: str, is_private: bool = False):
            """Delete a configuration profile."""
            try:
                success = delete_profile(profile_name, is_private)
                if success:
                    return {"message": f"Profile '{profile_name}' deleted successfully"}
                else:
                    raise HTTPException(status_code=404, detail="Profile not found")
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))
        
        @self.fastapi_app.get("/api/statistics")
        async def get_statistics():
            """Get compression statistics."""
            return self.app.get_statistics()
        
        @self.fastapi_app.post("/api/stop")
        async def stop_operation():
            """Stop current operation."""
            if self.app.signal_handler:
                self.app.signal_handler.shutdown_event.set()
            return {"message": "Stop signal sent"}
        
        @self.fastapi_app.delete("/api/files")
        async def clear_files():
            """Clear discovered files."""
            self.discovered_files.clear()
            return {"message": "Files cleared"}
        
        @self.fastapi_app.delete("/api/results")
        async def clear_results():
            """Clear compression results."""
            self.compression_results.clear()
            return {"message": "Results cleared"}
        
        @self.fastapi_app.get("/api/export/results")
        async def export_results():
            """Export results as CSV."""
            if not self.compression_results:
                raise HTTPException(status_code=404, detail="No results to export")
            
            # Generate CSV content
            import io
            import csv
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Header
            writer.writerow([
                "File Name", "Path", "Status", "Size Before (MB)", 
                "Size After (MB)", "Space Saved (MB)", "Compression Ratio (%)",
                "Method", "Duration (s)", "Error"
            ])
            
            # Data
            for result in self.compression_results:
                writer.writerow([
                    result.file_path.name,
                    str(result.file_path),
                    "Success" if result.success else "Failed",
                    f"{result.size_before / (1024**2):.2f}",
                    f"{result.size_after / (1024**2):.2f}",
                    f"{result.space_saved_mb:.2f}",
                    f"{result.compression_ratio:.2f}",
                    result.compression_method,
                    f"{result.duration_seconds:.2f}",
                    result.error_message or ""
                ])
            
            # Return as file
            from fastapi.responses import StreamingResponse
            output.seek(0)
            
            return StreamingResponse(
                io.BytesIO(output.getvalue().encode()),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=vhdx_compression_results.csv"}
            )
    
    async def _scan_files_async(self, root_paths: Optional[List[str]]):
        """Async wrapper for file scanning."""
        with self.operation_lock:
            self.current_operation = "scanning"
        
        try:
            await self.ws_manager.send_status("Scanning for VHDX files...")
            
            # Convert root paths if provided
            paths = None
            if root_paths:
                paths = [Path(p) for p in root_paths]
            
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            files = await loop.run_in_executor(
                None, self.app.discover_vhdx_files, paths
            )
            
            self.discovered_files = files
            
            await self.ws_manager.send_message({
                "type": "scan_complete",
                "files_count": len(files),
                "total_size_gb": sum(f.size_gb for f in files)
            })
            
            await self.ws_manager.send_status(f"Found {len(files)} VHDX files")
        
        except Exception as e:
            self.logger.error(f"Scan failed: {e}")
            await self.ws_manager.send_message({
                "type": "error",
                "message": f"Scan failed: {e}"
            })
        
        finally:
            with self.operation_lock:
                self.current_operation = None
    
    async def _compress_files_async(self, dry_run: bool):
        """Async wrapper for file compression."""
        with self.operation_lock:
            self.current_operation = "compressing" if not dry_run else "dry_run"
        
        try:
            operation_name = "Simulating compression" if dry_run else "Compressing VHDX files"
            await self.ws_manager.send_status(f"{operation_name}...")
            
            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None, self.app.compress_vhdx_files, self.discovered_files, dry_run
            )
            
            self.compression_results = results
            
            successful = len([r for r in results if r.success])
            total_saved_mb = sum(r.space_saved_mb for r in results if r.success)
            
            await self.ws_manager.send_message({
                "type": "compress_complete",
                "total_files": len(results),
                "successful": successful,
                "failed": len(results) - successful,
                "total_saved_mb": total_saved_mb
            })
            
            await self.ws_manager.send_status(f"Compression complete: {successful}/{len(results)} successful")
        
        except Exception as e:
            self.logger.error(f"Compression failed: {e}")
            await self.ws_manager.send_message({
                "type": "error",
                "message": f"Compression failed: {e}"
            })
        
        finally:
            with self.operation_lock:
                self.current_operation = None
    
    def update_progress(self, current: int, total: int, message: str = ""):
        """Update progress callback."""
        asyncio.create_task(self.ws_manager.send_progress(current, total, message))
    
    def update_status(self, message: str):
        """Update status callback."""
        asyncio.create_task(self.ws_manager.send_status(message))
    
    def get_html_content(self) -> str:
        """Generate main HTML page."""
        return '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VHDX Compression Tool</title>
    <style>
        :root {
            /* Light theme variables */
            --bg-primary: #f5f5f5;
            --bg-secondary: #ffffff;
            --bg-accent: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            --text-primary: #333333;
            --text-secondary: #666666;
            --text-on-accent: #ffffff;
            --border-color: #e0e0e0;
            --shadow: rgba(0,0,0,0.1);
            --btn-primary: #007bff;
            --btn-primary-hover: #0056b3;
            --btn-success: #28a745;
            --btn-success-hover: #1e7e34;
            --btn-warning: #ffc107;
            --btn-warning-hover: #e0a800;
            --btn-danger: #dc3545;
            --btn-danger-hover: #c82333;
            --btn-secondary: #6c757d;
            --btn-secondary-hover: #545b62;
            --input-bg: #ffffff;
            --input-border: #ced4da;
            --input-focus: #80bdff;
        }
        
        [data-theme="dark"] {
            --bg-primary: #1a1a1a;
            --bg-secondary: #2d2d2d;
            --bg-accent: linear-gradient(135deg, #4a5568 0%, #2d3748 100%);
            --text-primary: #ffffff;
            --text-secondary: #cbd5e0;
            --text-on-accent: #ffffff;
            --border-color: #4a5568;
            --shadow: rgba(0,0,0,0.3);
            --btn-primary: #4299e1;
            --btn-primary-hover: #3182ce;
            --btn-success: #48bb78;
            --btn-success-hover: #38a169;
            --btn-warning: #ed8936;
            --btn-warning-hover: #dd6b20;
            --btn-danger: #f56565;
            --btn-danger-hover: #e53e3e;
            --btn-secondary: #718096;
            --btn-secondary-hover: #4a5568;
            --input-bg: #4a5568;
            --input-border: #718096;
            --input-focus: #63b3ed;
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-primary);
            transition: background-color 0.3s ease, color 0.3s ease;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        
        .header {
            background: var(--bg-accent);
            color: var(--text-on-accent);
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 20px;
            text-align: center;
            position: relative;
        }
        
        .theme-toggle {
            position: absolute;
            top: 10px;
            right: 15px;
            background: rgba(255,255,255,0.2);
            border: 1px solid rgba(255,255,255,0.3);
            border-radius: 20px;
            padding: 5px 15px;
            color: var(--text-on-accent);
            cursor: pointer;
            font-size: 14px;
            transition: background-color 0.3s ease;
        }
        
        .theme-toggle:hover {
            background: rgba(255,255,255,0.3);
        }
        
        .controls {
            background: var(--bg-secondary);
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 20px;
            box-shadow: 0 2px 10px var(--shadow);
            border: 1px solid var(--border-color);
        }
        
        .button-group {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        
        button {
            padding: 10px 20px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 14px;
            transition: background-color 0.3s;
        }
        
        .btn-primary {
            background-color: var(--btn-primary);
            color: white;
        }
        
        .btn-primary:hover:not(:disabled) {
            background-color: var(--btn-primary-hover);
        }
        
        .btn-success {
            background-color: var(--btn-success);
            color: white;
        }
        
        .btn-success:hover:not(:disabled) {
            background-color: var(--btn-success-hover);
        }
        
        .btn-warning {
            background-color: var(--btn-warning);
            color: #212529;
        }
        
        .btn-warning:hover:not(:disabled) {
            background-color: var(--btn-warning-hover);
        }
        
        .btn-danger {
            background-color: var(--btn-danger);
            color: white;
        }
        
        .btn-danger:hover:not(:disabled) {
            background-color: var(--btn-danger-hover);
        }
        
        .btn-secondary {
            background-color: var(--btn-secondary);
            color: white;
        }
        
        .btn-secondary:hover:not(:disabled) {
            background-color: var(--btn-secondary-hover);
        }
        
        .btn-small {
            padding: 4px 8px;
            font-size: 12px;
            margin: 2px;
        }
        
        button:disabled {
            opacity: 0.6;
            cursor: not-allowed;
        }
        
        .progress-section {
            margin: 20px 0;
        }
        
        .progress-bar {
            width: 100%;
            height: 20px;
            background-color: #e9ecef;
            border-radius: 10px;
            overflow: hidden;
            margin-bottom: 10px;
        }
        
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #28a745, #20c997);
            width: 0%;
            transition: width 0.3s ease;
        }
        
        .status {
            font-size: 14px;
            color: #666;
            margin-bottom: 10px;
        }
        
        .tabs {
            background: white;
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        
        .tab-buttons {
            display: flex;
            background-color: #f8f9fa;
            border-bottom: 1px solid #dee2e6;
        }
        
        .tab-button {
            flex: 1;
            padding: 15px;
            border: none;
            background: none;
            cursor: pointer;
            font-size: 14px;
            transition: background-color 0.3s;
        }
        
        .tab-button.active {
            background-color: white;
            border-bottom: 2px solid #007bff;
        }
        
        .tab-content {
            padding: 20px;
            min-height: 400px;
        }
        
        .tab-pane {
            display: none;
        }
        
        .tab-pane.active {
            display: block;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }
        
        th, td {
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #dee2e6;
        }
        
        th {
            background-color: #f8f9fa;
            font-weight: 600;
        }
        
        .success-row {
            color: #28a745;
        }
        
        .failed-row {
            color: #dc3545;
        }
        
        .summary {
            background-color: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 20px;
        }
        
        .stat-card {
            background-color: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            text-align: center;
        }
        
        .stat-value {
            font-size: 24px;
            font-weight: bold;
            color: #007bff;
        }
        
        .stat-label {
            font-size: 14px;
            color: #666;
            margin-top: 5px;
        }
        
        .log-container {
            background-color: #f8f9fa;
            padding: 15px;
            border-radius: 5px;
            height: 300px;
            overflow-y: auto;
            font-family: monospace;
            font-size: 12px;
            white-space: pre-wrap;
        }
        
        /* Profile Management Styles */
        .profile-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        
        .profile-grid {
            display: flex;
            flex-direction: column;
            gap: 20px;
        }
        
        .profile-section h4 {
            color: #495057;
            border-bottom: 2px solid #dee2e6;
            padding-bottom: 5px;
            margin-bottom: 15px;
        }
        
        .profile-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px;
            border: 1px solid #dee2e6;
            border-radius: 5px;
            background-color: #fff;
            margin-bottom: 10px;
        }
        
        .profile-info {
            display: flex;
            flex-direction: column;
        }
        
        .profile-name {
            font-weight: bold;
            font-size: 16px;
            color: #495057;
        }
        
        .profile-type {
            font-size: 12px;
            color: #6c757d;
            margin-top: 2px;
        }
        
        .profile-actions {
            display: flex;
            gap: 5px;
        }
        
        .no-profiles {
            text-align: center;
            color: #6c757d;
            font-style: italic;
            padding: 40px;
        }
        
        .modal {
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0,0,0,0.5);
        }
        
        .modal-content {
            background-color: #fff;
            margin: 5% auto;
            padding: 0;
            border-radius: 8px;
            width: 500px;
            max-width: 90%;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        
        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 20px;
            border-bottom: 1px solid #dee2e6;
        }
        
        .modal-header h4 {
            margin: 0;
            color: #495057;
        }
        
        .close {
            font-size: 24px;
            font-weight: bold;
            cursor: pointer;
            color: #aaa;
        }
        
        .close:hover {
            color: #000;
        }
        
        .modal-body {
            padding: 20px;
        }
        
        .modal-footer {
            display: flex;
            justify-content: flex-end;
            gap: 10px;
            padding: 20px;
            border-top: 1px solid #dee2e6;
        }
        
        .form-group {
            margin-bottom: 15px;
        }
        
        .form-group label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
            color: #495057;
        }
        
        .form-group input[type="text"], .form-group input[type="number"] {
            width: 100%;
            padding: 8px 12px;
            border: 1px solid #ced4da;
            border-radius: 4px;
            font-size: 14px;
        }
        
        .form-group input[type="text"]:focus, .form-group input[type="number"]:focus {
            outline: none;
            border-color: #007bff;
            box-shadow: 0 0 0 2px rgba(0,123,255,0.25);
        }
        
        .log-entry {
            margin-bottom: 5px;
            padding: 2px 0;
        }
        
        .log-error {
            color: #dc3545;
        }
        
        .log-warning {
            color: #ffc107;
        }
        
        .log-success {
            color: #28a745;
        }
        
        .config-section {
            margin-bottom: 20px;
            padding: 15px;
            background-color: #f8f9fa;
            border-radius: 5px;
        }
        
        .config-section h4 {
            margin-bottom: 10px;
            color: #007bff;
        }
        
        .form-group {
            margin-bottom: 15px;
        }
        
        .form-group label {
            display: block;
            margin-bottom: 5px;
            font-weight: 600;
        }
        
        input, select, textarea {
            width: 100%;
            padding: 8px;
            border: 1px solid #ced4da;
            border-radius: 4px;
            font-size: 14px;
        }
        
        .checkbox-group {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .checkbox-group input {
            width: auto;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <button class="theme-toggle" onclick="toggleTheme()" id="themeToggle">[Dark] Dark</button>
            <h1>[Compress] VHDX Compression Tool</h1>
            <p>Enterprise VHDX file compression with web interface</p>
        </div>
        
        <div class="controls">
            <div class="button-group">
                <button id="scanBtn" class="btn-primary" onclick="scanFiles()">[Scan] Scan Files</button>
                <button id="compressBtn" class="btn-success" onclick="compressFiles()" disabled>[Compress] Compress Files</button>
                <button id="dryRunBtn" class="btn-warning" onclick="dryRun()" disabled>[Test] Dry Run</button>
                <button id="stopBtn" class="btn-danger" onclick="stopOperation()" disabled>[Stop] Stop</button>
                <button id="configBtn" class="btn-primary" onclick="showConfig()">[Settings] Settings</button>
                <button id="profileBtn" class="btn-secondary" onclick="showProfiles()">[Profiles] Profiles</button>
            </div>
            
            <div class="progress-section">
                <div class="status" id="statusText">Ready</div>
                <div class="progress-bar">
                    <div class="progress-fill" id="progressFill"></div>
                </div>
                <div id="progressText"></div>
            </div>
        </div>
        
        <div class="tabs">
            <div class="tab-buttons">
                <button class="tab-button active" onclick="showTab('files')">📁 Discovered Files</button>
                <button class="tab-button" onclick="showTab('results')">📊 Results</button>
                <button class="tab-button" onclick="showTab('stats')">📈 Statistics</button>
                <button class="tab-button" onclick="showTab('logs')">[Profiles] Logs</button>
                <button class="tab-button" onclick="showTab('config')">[Settings] Configuration</button>
                <button class="tab-button" onclick="showTab('profiles')">[Profiles] Profiles</button>
            </div>
            
            <div class="tab-content">
                <div id="files-tab" class="tab-pane active">
                    <div class="summary" id="filesSummary">No files discovered</div>
                    <div style="overflow-x: auto;">
                        <table id="filesTable">
                            <thead>
                                <tr>
                                    <th>File Name</th>
                                    <th>Size (GB)</th>
                                    <th>In Use</th>
                                    <th>Path</th>
                                </tr>
                            </thead>
                            <tbody id="filesTableBody">
                            </tbody>
                        </table>
                    </div>
                </div>
                
                <div id="results-tab" class="tab-pane">
                    <div class="summary" id="resultsSummary">No results</div>
                    <button class="btn-primary" onclick="exportResults()" id="exportBtn" disabled>💾 Export Results</button>
                    <div style="overflow-x: auto;">
                        <table id="resultsTable">
                            <thead>
                                <tr>
                                    <th>File Name</th>
                                    <th>Status</th>
                                    <th>Size Before</th>
                                    <th>Size After</th>
                                    <th>Space Saved</th>
                                    <th>Method</th>
                                </tr>
                            </thead>
                            <tbody id="resultsTableBody">
                            </tbody>
                        </table>
                    </div>
                </div>
                
                <div id="stats-tab" class="tab-pane">
                    <div class="stats-grid" id="statsGrid">
                        <!-- Statistics will be populated here -->
                    </div>
                </div>
                
                <div id="logs-tab" class="tab-pane">
                    <div style="margin-bottom: 10px;">
                        <button class="btn-primary" onclick="clearLogs()">🗑️ Clear Logs</button>
                    </div>
                    <div class="log-container" id="logContainer">
                        <!-- Logs will be populated here -->
                    </div>
                </div>
                
                <div id="config-tab" class="tab-pane">
                    <div id="configContainer">
                        <!-- Configuration form will be populated here -->
                    </div>
                    <div style="margin-top: 20px;">
                        <button class="btn-success" onclick="saveConfig()">💾 Save Configuration</button>
                        <button class="btn-warning" onclick="loadConfig()">🔄 Reload Configuration</button>
                    </div>
                </div>
                
                <div id="profiles-tab" class="tab-pane">
                    <div class="profile-header">
                        <h3>Configuration Profiles</h3>
                        <div class="button-group">
                            <button class="btn-primary" onclick="createProfile()">➕ Create New</button>
                            <button class="btn-secondary" onclick="refreshProfiles()">🔄 Refresh</button>
                        </div>
                    </div>
                    
                    <div class="profile-list" id="profileList">
                        <!-- Profile list will be populated here -->
                    </div>
                    
                    <!-- Profile creation modal -->
                    <div id="profileModal" class="modal" style="display: none;">
                        <div class="modal-content">
                            <div class="modal-header">
                                <h4 id="profileModalTitle">Create New Profile</h4>
                                <span class="close" onclick="closeProfileModal()">&times;</span>
                            </div>
                            <div class="modal-body">
                                <div class="form-group">
                                    <label for="profileName">Profile Name:</label>
                                    <input type="text" id="profileName" placeholder="Enter profile name">
                                </div>
                                <div class="form-group">
                                    <label for="profileDescription">Description:</label>
                                    <input type="text" id="profileDescription" placeholder="Enter description (optional)">
                                </div>
                                <div class="form-group">
                                    <label>Profile Type:</label>
                                    <div>
                                        <input type="radio" id="profilePublic" name="profileType" value="public" checked>
                                        <label for="profilePublic">Public (Shared)</label>
                                    </div>
                                    <div>
                                        <input type="radio" id="profilePrivate" name="profileType" value="private">
                                        <label for="profilePrivate">Private (User-specific)</label>
                                    </div>
                                </div>
                                <div class="form-group" id="sourceConfigGroup">
                                    <label>Source Configuration:</label>
                                    <div>
                                        <input type="radio" id="sourceCurrent" name="sourceConfig" value="current" checked>
                                        <label for="sourceCurrent">Current Configuration</label>
                                    </div>
                                    <div>
                                        <input type="radio" id="sourceDefault" name="sourceConfig" value="default">
                                        <label for="sourceDefault">Default Configuration</label>
                                    </div>
                                </div>
                                <div class="form-group" id="duplicateSourceGroup" style="display: none;">
                                    <label for="duplicateSource">Source Profile:</label>
                                    <input type="text" id="duplicateSource" readonly>
                                </div>
                            </div>
                            <div class="modal-footer">
                                <button class="btn-primary" onclick="submitProfile()">Create</button>
                                <button class="btn-secondary" onclick="closeProfileModal()">Cancel</button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Theme management
        let currentTheme = localStorage.getItem('theme') || 'light';
        
        function initTheme() {
            // Apply saved theme on page load
            document.documentElement.setAttribute('data-theme', currentTheme);
            updateThemeToggleButton();
        }
        
        function toggleTheme() {
            currentTheme = currentTheme === 'light' ? 'dark' : 'light';
            document.documentElement.setAttribute('data-theme', currentTheme);
            localStorage.setItem('theme', currentTheme);
            updateThemeToggleButton();
        }
        
        function updateThemeToggleButton() {
            const toggleBtn = document.getElementById('themeToggle');
            if (toggleBtn) {
                toggleBtn.textContent = currentTheme === 'light' ? '[Dark] Dark' : '☀️ Light';
            }
        }
        
        // Initialize theme on page load
        document.addEventListener('DOMContentLoaded', initTheme);
        
        // WebSocket connection
        let ws = null;
        let currentConfig = {};
        let currentProfiles = { public: [], private: [] };
        let profileModalMode = 'create'; // 'create' or 'duplicate'
        let duplicateSourceProfile = null;

        function connectWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/ws`;
            
            ws = new WebSocket(wsUrl);
            
            ws.onopen = function() {
                console.log('WebSocket connected');
            };
            
            ws.onmessage = function(event) {
                const data = JSON.parse(event.data);
                handleWebSocketMessage(data);
            };
            
            ws.onclose = function() {
                console.log('WebSocket disconnected, attempting to reconnect...');
                setTimeout(connectWebSocket, 5000);
            };
        }

        function handleWebSocketMessage(data) {
            switch(data.type) {
                case 'progress':
                    updateProgress(data.current, data.total, data.message);
                    break;
                case 'status':
                    updateStatus(data.message);
                    break;
                case 'log':
                    addLogEntry(data.level, data.message, data.timestamp);
                    break;
                case 'scan_complete':
                    refreshFiles();
                    updateButtons();
                    break;
                case 'compress_complete':
                    refreshResults();
                    refreshStats();
                    updateButtons();
                    break;
                case 'error':
                    alert('Error: ' + data.message);
                    updateButtons();
                    break;
            }
        }

        function updateProgress(current, total, message) {
            const progressFill = document.getElementById('progressFill');
            const progressText = document.getElementById('progressText');
            
            if (total > 0) {
                const percentage = (current / total) * 100;
                progressFill.style.width = percentage + '%';
            }
            
            if (message) {
                progressText.textContent = message;
            }
        }

        function updateStatus(message) {
            document.getElementById('statusText').textContent = message;
        }

        function addLogEntry(level, message, timestamp) {
            const logContainer = document.getElementById('logContainer');
            const logEntry = document.createElement('div');
            logEntry.className = 'log-entry log-' + level.toLowerCase();
            
            const time = new Date(timestamp * 1000).toLocaleTimeString();
            logEntry.textContent = `[${time}] ${level}: ${message}`;
            
            logContainer.appendChild(logEntry);
            logContainer.scrollTop = logContainer.scrollHeight;
        }

        async function scanFiles() {
            try {
                updateButtons(true);
                const response = await fetch('/api/scan', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({})
                });
                
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
            } catch (error) {
                alert('Failed to start scan: ' + error.message);
                updateButtons();
            }
        }

        async function compressFiles() {
            if (!confirm('This will compress VHDX files in place. Continue?')) {
                return;
            }
            
            try {
                updateButtons(true);
                const response = await fetch('/api/compress', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ dry_run: false })
                });
                
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
            } catch (error) {
                alert('Failed to start compression: ' + error.message);
                updateButtons();
            }
        }

        async function dryRun() {
            try {
                updateButtons(true);
                const response = await fetch('/api/compress', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ dry_run: true })
                });
                
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
            } catch (error) {
                alert('Failed to start dry run: ' + error.message);
                updateButtons();
            }
        }

        async function stopOperation() {
            try {
                await fetch('/api/stop', { method: 'POST' });
            } catch (error) {
                console.error('Failed to stop operation:', error);
            }
        }

        function updateButtons(operationRunning = false) {
            document.getElementById('scanBtn').disabled = operationRunning;
            document.getElementById('compressBtn').disabled = operationRunning;
            document.getElementById('dryRunBtn').disabled = operationRunning;
            document.getElementById('stopBtn').disabled = !operationRunning;
            
            // Enable compress/dry run buttons only if files are discovered
            if (!operationRunning) {
                fetch('/api/files')
                    .then(response => response.json())
                    .then(files => {
                        const hasFiles = files.length > 0;
                        document.getElementById('compressBtn').disabled = !hasFiles;
                        document.getElementById('dryRunBtn').disabled = !hasFiles;
                    });
            }
        }

        async function refreshFiles() {
            try {
                const response = await fetch('/api/files');
                const files = await response.json();
                
                const tbody = document.getElementById('filesTableBody');
                tbody.innerHTML = '';
                
                files.forEach(file => {
                    const row = tbody.insertRow();
                    row.insertCell().textContent = file.name;
                    row.insertCell().textContent = file.size_gb.toFixed(2);
                    row.insertCell().textContent = file.is_in_use ? 'Yes' : 'No';
                    row.insertCell().textContent = file.path;
                });
                
                const totalSize = files.reduce((sum, file) => sum + file.size_gb, 0);
                document.getElementById('filesSummary').textContent = 
                    `${files.length} files found, ${totalSize.toFixed(2)} GB total`;
                
            } catch (error) {
                console.error('Failed to refresh files:', error);
            }
        }

        async function refreshResults() {
            try {
                const response = await fetch('/api/results');
                const results = await response.json();
                
                const tbody = document.getElementById('resultsTableBody');
                tbody.innerHTML = '';
                
                results.forEach(result => {
                    const row = tbody.insertRow();
                    row.className = result.success ? 'success-row' : 'failed-row';
                    
                    row.insertCell().textContent = result.file_name;
                    row.insertCell().textContent = result.success ? '[PASS] Success' : '[FAIL] Failed';
                    row.insertCell().textContent = (result.size_before / (1024*1024)).toFixed(1) + ' MB';
                    row.insertCell().textContent = (result.size_after / (1024*1024)).toFixed(1) + ' MB';
                    row.insertCell().textContent = result.success ? 
                        result.space_saved_mb.toFixed(1) + ' MB' : 'N/A';
                    row.insertCell().textContent = result.compression_method;
                });
                
                const successful = results.filter(r => r.success).length;
                const failed = results.length - successful;
                const totalSaved = results.reduce((sum, r) => sum + (r.success ? r.space_saved_mb : 0), 0);
                
                document.getElementById('resultsSummary').textContent = 
                    `${successful} successful, ${failed} failed, ${totalSaved.toFixed(1)} MB saved`;
                
                document.getElementById('exportBtn').disabled = results.length === 0;
                
            } catch (error) {
                console.error('Failed to refresh results:', error);
            }
        }

        async function refreshStats() {
            try {
                const response = await fetch('/api/statistics');
                const stats = await response.json();
                
                const statsGrid = document.getElementById('statsGrid');
                statsGrid.innerHTML = `
                    <div class="stat-card">
                        <div class="stat-value">${stats.files_processed}</div>
                        <div class="stat-label">Files Processed</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${stats.files_successful}</div>
                        <div class="stat-label">Successful</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${stats.files_failed}</div>
                        <div class="stat-label">Failed</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${stats.total_space_saved_mb.toFixed(1)} MB</div>
                        <div class="stat-label">Space Saved</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${stats.average_compression_ratio.toFixed(1)}%</div>
                        <div class="stat-label">Avg Compression</div>
                    </div>
                `;
                
            } catch (error) {
                console.error('Failed to refresh statistics:', error);
            }
        }

        async function loadConfig() {
            try {
                const response = await fetch('/api/config');
                currentConfig = await response.json();
                renderConfigForm();
            } catch (error) {
                console.error('Failed to load configuration:', error);
            }
        }

        function renderConfigForm() {
            const container = document.getElementById('configContainer');
            container.innerHTML = `
                <div class="config-section">
                    <h4>General Settings</h4>
                    <div class="form-group">
                        <label>Minimum File Size (GB):</label>
                        <input type="number" id="minFileSize" step="0.1" 
                               value="${currentConfig.general?.min_file_size_gb || 0.1}">
                    </div>
                    <div class="form-group">
                        <label>Max Retries:</label>
                        <input type="number" id="maxRetries" 
                               value="${currentConfig.general?.max_retries || 5}">
                    </div>
                    <div class="form-group checkbox-group">
                        <input type="checkbox" id="showProgress" 
                               ${currentConfig.general?.show_progress ? 'checked' : ''}>
                        <label for="showProgress">Show Progress</label>
                    </div>
                    <div class="form-group checkbox-group">
                        <input type="checkbox" id="verboseLogging" 
                               ${currentConfig.general?.verbose_logging ? 'checked' : ''}>
                        <label for="verboseLogging">Verbose Logging</label>
                    </div>
                </div>
                
                <div class="config-section">
                    <h4>Compression Settings</h4>
                    <div class="form-group">
                        <label>Preferred Method:</label>
                        <select id="preferredMethod">
                            <option value="auto" ${currentConfig.compression?.preferred_method === 'auto' ? 'selected' : ''}>Auto</option>
                            <option value="optimize_vhd" ${currentConfig.compression?.preferred_method === 'optimize_vhd' ? 'selected' : ''}>Optimize VHD</option>
                            <option value="diskpart" ${currentConfig.compression?.preferred_method === 'diskpart' ? 'selected' : ''}>DiskPart</option>
                        </select>
                    </div>
                    <div class="form-group checkbox-group">
                        <input type="checkbox" id="createBackup" 
                               ${currentConfig.compression?.create_backup_by_default ? 'checked' : ''}>
                        <label for="createBackup">Create Backup by Default</label>
                    </div>
                    <div class="form-group checkbox-group">
                        <input type="checkbox" id="preferHardlinks" 
                               ${currentConfig.compression?.prefer_hardlinks ? 'checked' : ''}>
                        <label for="preferHardlinks">Prefer Hardlinks for Backups</label>
                    </div>
                </div>
                
                <div class="config-section">
                    <h4>Performance Settings</h4>
                    <div class="form-group checkbox-group">
                        <input type="checkbox" id="enableParallel" 
                               ${currentConfig.performance?.enable_parallel ? 'checked' : ''}>
                        <label for="enableParallel">Enable Parallel Processing</label>
                    </div>
                    <div class="form-group">
                        <label>Max Parallel Jobs:</label>
                        <input type="number" id="maxParallelJobs" min="1" 
                               value="${currentConfig.performance?.max_parallel_jobs || 2}">
                    </div>
                    <div class="form-group">
                        <label>I/O Throttle Delay (ms):</label>
                        <input type="number" id="ioThrottleDelay" min="0" 
                               value="${currentConfig.performance?.io_throttle_delay || 100}">
                    </div>
                </div>
            `;
        }

        async function saveConfig() {
            try {
                // Update config object with form values
                currentConfig.general.min_file_size_gb = parseFloat(document.getElementById('minFileSize').value);
                currentConfig.general.max_retries = parseInt(document.getElementById('maxRetries').value);
                currentConfig.general.show_progress = document.getElementById('showProgress').checked;
                currentConfig.general.verbose_logging = document.getElementById('verboseLogging').checked;
                
                currentConfig.compression.preferred_method = document.getElementById('preferredMethod').value;
                currentConfig.compression.create_backup_by_default = document.getElementById('createBackup').checked;
                currentConfig.compression.prefer_hardlinks = document.getElementById('preferHardlinks').checked;
                
                currentConfig.performance.enable_parallel = document.getElementById('enableParallel').checked;
                currentConfig.performance.max_parallel_jobs = parseInt(document.getElementById('maxParallelJobs').value);
                currentConfig.performance.io_throttle_delay = parseInt(document.getElementById('ioThrottleDelay').value);
                
                const response = await fetch('/api/config', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ config: currentConfig })
                });
                
                if (response.ok) {
                    alert('Configuration saved successfully!');
                } else {
                    throw new Error('Failed to save configuration');
                }
                
            } catch (error) {
                alert('Failed to save configuration: ' + error.message);
            }
        }

        function showTab(tabName) {
            // Hide all tab panes
            document.querySelectorAll('.tab-pane').forEach(pane => {
                pane.classList.remove('active');
            });
            
            // Remove active class from all tab buttons
            document.querySelectorAll('.tab-button').forEach(button => {
                button.classList.remove('active');
            });
            
            // Show selected tab pane
            document.getElementById(tabName + '-tab').classList.add('active');
            
            // Add active class to clicked button
            event.target.classList.add('active');
            
            // Refresh data for specific tabs
            switch(tabName) {
                case 'files':
                    refreshFiles();
                    break;
                case 'results':
                    refreshResults();
                    break;
                case 'stats':
                    refreshStats();
                    break;
                case 'config':
                    loadConfig();
                    break;
            }
        }

        function showConfig() {
            showTab('config');
        }

        function clearLogs() {
            document.getElementById('logContainer').innerHTML = '';
        }

        async function exportResults() {
            try {
                const response = await fetch('/api/export/results');
                if (response.ok) {
                    const blob = await response.blob();
                    const url = window.URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = 'vhdx_compression_results.csv';
                    document.body.appendChild(a);
                    a.click();
                    window.URL.revokeObjectURL(url);
                    document.body.removeChild(a);
                } else {
                    throw new Error('Export failed');
                }
            } catch (error) {
                alert('Failed to export results: ' + error.message);
            }
        }

        // Profile Management Functions
        async function loadProfiles() {
            try {
                const response = await fetch('/api/profiles');
                currentProfiles = await response.json();
                renderProfileList();
            } catch (error) {
                console.error('Failed to load profiles:', error);
            }
        }

        function renderProfileList() {
            const container = document.getElementById('profileList');
            let html = '<div class="profile-grid">';
            
            // Public profiles
            if (currentProfiles.public && currentProfiles.public.length > 0) {
                html += '<div class="profile-section"><h4>Public Profiles</h4>';
                for (const profileName of currentProfiles.public) {
                    html += `
                        <div class="profile-item">
                            <div class="profile-info">
                                <span class="profile-name">${profileName}</span>
                                <span class="profile-type">Public</span>
                            </div>
                            <div class="profile-actions">
                                <button class="btn-small btn-primary" onclick="loadProfile('${profileName}', false)">Load</button>
                                <button class="btn-small btn-secondary" onclick="duplicateProfile('${profileName}', false)">Duplicate</button>
                                <button class="btn-small btn-danger" onclick="deleteProfile('${profileName}', false)">Delete</button>
                            </div>
                        </div>
                    `;
                }
                html += '</div>';
            }
            
            // Private profiles
            if (currentProfiles.private && currentProfiles.private.length > 0) {
                html += '<div class="profile-section"><h4>Private Profiles</h4>';
                for (const profileName of currentProfiles.private) {
                    html += `
                        <div class="profile-item">
                            <div class="profile-info">
                                <span class="profile-name">${profileName}</span>
                                <span class="profile-type">Private</span>
                            </div>
                            <div class="profile-actions">
                                <button class="btn-small btn-primary" onclick="loadProfile('${profileName}', true)">Load</button>
                                <button class="btn-small btn-secondary" onclick="duplicateProfile('${profileName}', true)">Duplicate</button>
                                <button class="btn-small btn-danger" onclick="deleteProfile('${profileName}', true)">Delete</button>
                            </div>
                        </div>
                    `;
                }
                html += '</div>';
            }
            
            if ((!currentProfiles.public || currentProfiles.public.length === 0) && 
                (!currentProfiles.private || currentProfiles.private.length === 0)) {
                html += '<div class="no-profiles">No profiles found. Create your first profile!</div>';
            }
            
            html += '</div>';
            container.innerHTML = html;
        }

        async function loadProfile(profileName, isPrivate) {
            try {
                const response = await fetch('/api/profiles/load', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: profileName, is_private: isPrivate })
                });
                
                if (response.ok) {
                    const result = await response.json();
                    alert(result.message);
                    await loadConfig();
                } else {
                    const error = await response.json();
                    throw new Error(error.detail);
                }
            } catch (error) {
                alert('Failed to load profile: ' + error.message);
            }
        }

        function createProfile() {
            profileModalMode = 'create';
            duplicateSourceProfile = null;
            document.getElementById('profileModalTitle').textContent = 'Create New Profile';
            document.getElementById('profileName').value = '';
            document.getElementById('profileDescription').value = '';
            document.getElementById('profilePublic').checked = true;
            document.getElementById('sourceCurrent').checked = true;
            document.getElementById('sourceConfigGroup').style.display = 'block';
            document.getElementById('duplicateSourceGroup').style.display = 'none';
            document.getElementById('profileModal').style.display = 'block';
        }

        function duplicateProfile(profileName, isPrivate) {
            profileModalMode = 'duplicate';
            duplicateSourceProfile = { name: profileName, is_private: isPrivate };
            document.getElementById('profileModalTitle').textContent = 'Duplicate Profile';
            document.getElementById('profileName').value = '';
            document.getElementById('profileDescription').value = '';
            document.getElementById('profilePublic').checked = true;
            document.getElementById('duplicateSource').value = `${profileName} (${isPrivate ? 'Private' : 'Public'})`;
            document.getElementById('sourceConfigGroup').style.display = 'none';
            document.getElementById('duplicateSourceGroup').style.display = 'block';
            document.getElementById('profileModal').style.display = 'block';
        }

        async function deleteProfile(profileName, isPrivate) {
            if (!confirm(`Are you sure you want to delete the profile '${profileName}'? This action cannot be undone.`)) {
                return;
            }
            
            try {
                const response = await fetch(`/api/profiles/${profileName}?is_private=${isPrivate}`, {
                    method: 'DELETE'
                });
                
                if (response.ok) {
                    const result = await response.json();
                    alert(result.message);
                    await refreshProfiles();
                } else {
                    const error = await response.json();
                    throw new Error(error.detail);
                }
            } catch (error) {
                alert('Failed to delete profile: ' + error.message);
            }
        }

        async function submitProfile() {
            const name = document.getElementById('profileName').value.trim();
            const description = document.getElementById('profileDescription').value.trim();
            const isPrivate = document.getElementById('profilePrivate').checked;
            
            if (!name) {
                alert('Profile name is required.');
                return;
            }
            
            if (!name.match(/^[a-zA-Z0-9_-]+$/)) {
                alert('Profile name must be alphanumeric (with underscores/hyphens).');
                return;
            }
            
            try {
                let response;
                
                if (profileModalMode === 'create') {
                    const useDefault = document.getElementById('sourceDefault').checked;
                    const sourceConfig = useDefault ? null : currentConfig;
                    
                    response = await fetch('/api/profiles/create', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            name: name,
                            description: description,
                            is_private: isPrivate,
                            source_config: sourceConfig
                        })
                    });
                } else {
                    response = await fetch('/api/profiles/duplicate', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            source_name: duplicateSourceProfile.name,
                            target_name: name,
                            source_private: duplicateSourceProfile.is_private,
                            target_private: isPrivate
                        })
                    });
                }
                
                if (response.ok) {
                    const result = await response.json();
                    alert(result.message);
                    closeProfileModal();
                    await refreshProfiles();
                } else {
                    const error = await response.json();
                    throw new Error(error.detail);
                }
            } catch (error) {
                alert('Failed to create profile: ' + error.message);
            }
        }

        function closeProfileModal() {
            document.getElementById('profileModal').style.display = 'none';
        }

        function showProfiles() {
            showTab('profiles');
            loadProfiles();
        }

        async function refreshProfiles() {
            await loadProfiles();
        }

        // Initialize application
        window.addEventListener('DOMContentLoaded', function() {
            connectWebSocket();
            loadConfig();
            loadProfiles();
            updateButtons();
            refreshFiles();
            refreshResults();
            refreshStats();
        });
    </script>
</body>
</html>
        '''
    
    def run(self):
        """Run the web GUI application."""
        host = self.config_manager.get('web_gui.host', '127.0.0.1')
        port = self.config_manager.get('web_gui.port', 8080)
        auto_open = self.config_manager.get('web_gui.auto_open_browser', True)
        
        # Open browser automatically
        if auto_open:
            url = f"http://{host}:{port}"
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()
        
        # Run server
        self.logger.info(f"Starting web GUI on {host}:{port}")
        uvicorn.run(
            self.fastapi_app,
            host=host,
            port=port,
            log_level="info"
        )