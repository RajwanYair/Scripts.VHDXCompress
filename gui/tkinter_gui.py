"""
Tkinter GUI Interface for VHDX Compression Tool
Provides desktop application with all CLI functionality
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import queue
import time
import platform
from pathlib import Path
from typing import Optional, List, Dict, Any

from src.core.main import VHDXCompressionTool, VHDXFile, CompressionResult
from src.utils.config import ConfigManager, save_config, list_profiles, load_profile, create_profile, duplicate_profile, delete_profile


class ThemeManager:
    """Manage light/dark themes for the GUI."""
    
    def __init__(self):
        self.themes = {
            'light': {
                'bg': '#ffffff',
                'fg': '#000000',
                'select_bg': '#0078d4',
                'select_fg': '#ffffff',
                'entry_bg': '#ffffff',
                'entry_fg': '#000000',
                'button_bg': '#e1e1e1',
                'button_fg': '#000000',
                'button_hover': '#d1d1d1',
                'button_pressed': '#c1c1c1',
                'frame_bg': '#f0f0f0',
                'text_bg': '#ffffff',
                'text_fg': '#000000',
                'listbox_bg': '#ffffff',
                'treeview_bg': '#ffffff',
                'treeview_header': '#f0f0f0',
                'menu_bg': '#f0f0f0',
                'progress_bg': '#0078d4',
                'progress_trough': '#e0e0e0'
            },
            'dark': {
                'bg': '#2d2d2d',
                'fg': '#ffffff',
                'select_bg': '#0078d4',
                'select_fg': '#ffffff',
                'entry_bg': '#404040',
                'entry_fg': '#ffffff',
                'button_bg': '#404040',
                'button_fg': '#ffffff',
                'button_hover': '#505050',
                'button_pressed': '#303030',
                'frame_bg': '#383838',
                'text_bg': '#2d2d2d',
                'text_fg': '#ffffff',
                'listbox_bg': '#353535',
                'treeview_bg': '#353535',
                'treeview_header': '#404040',
                'menu_bg': '#404040',
                'progress_bg': '#0078d4',
                'progress_trough': '#505050'
            }
        }
        
        # Theme state
        self.use_system_theme = True
        self.manual_theme = None
        self.current_theme = None
        
        # Load saved preference and set current theme
        self._load_theme_preference()
        self._update_current_theme()
    
    def _load_theme_preference(self):
        """Load saved theme preference from settings."""
        try:
            import configparser
            settings_path = Path("config/settings.ini")
            
            if settings_path.exists():
                config = configparser.ConfigParser()
                config.read(settings_path)
                
                if 'appearance' in config and 'theme' in config['appearance']:
                    theme = config['appearance']['theme']
                    if theme == 'system':
                        self.use_system_theme = True
                        self.manual_theme = None
                    elif theme in ['light', 'dark']:
                        self.use_system_theme = False
                        self.manual_theme = theme
                        
        except Exception as e:
            print(f"Warning: Could not load theme preference: {e}")
            # Keep defaults if loading fails
    
    def _update_current_theme(self):
        """Update current theme based on settings."""
        if self.use_system_theme:
            self.current_theme = self.detect_system_theme()
        else:
            self.current_theme = self.manual_theme or 'light'
    
    def get_theme_colors(self):
        """Get colors for the current theme."""
        self._update_current_theme()
        return self.themes.get(self.current_theme, self.themes['light'])
    
    def detect_system_theme(self) -> str:
        """Detect system theme preference."""
        try:
            if platform.system() == "Windows":
                # Try to detect Windows theme
                import winreg
                try:
                    registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
                    key = winreg.OpenKey(registry, r"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize")
                    value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                    winreg.CloseKey(key)
                    return 'light' if value else 'dark'
                except (OSError, FileNotFoundError):
                    pass
            elif platform.system() == "Darwin":  # macOS
                # Try to detect macOS theme
                import subprocess
                try:
                    result = subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'], 
                                          capture_output=True, text=True)
                    return 'dark' if 'Dark' in result.stdout else 'light'
                except:
                    pass
            # Default to light theme if detection fails
            return 'light'
        except:
            return 'light'
    
    def set_theme(self, theme_name: str):
        """Set current theme."""
        if theme_name in self.themes:
            self.current_theme = theme_name
    
    def apply_theme_to_widget(self, widget, colors: Dict[str, str]):
        """Apply theme colors to a widget."""
        try:
            widget_class = widget.winfo_class()
            
            if widget_class in ['Tk', 'Toplevel']:
                widget.configure(bg=colors['bg'])
            elif widget_class == 'Frame':
                widget.configure(bg=colors['frame_bg'])
            elif widget_class == 'Label':
                widget.configure(bg=colors['bg'], fg=colors['fg'])
            elif widget_class == 'Button':
                widget.configure(bg=colors['button_bg'], fg=colors['button_fg'],
                               activebackground=colors['select_bg'], activeforeground=colors['select_fg'])
            elif widget_class == 'Entry':
                widget.configure(bg=colors['entry_bg'], fg=colors['entry_fg'],
                               insertbackground=colors['fg'])
            elif widget_class in ['Text', 'ScrolledText']:
                widget.configure(bg=colors['text_bg'], fg=colors['text_fg'],
                               insertbackground=colors['fg'])
            elif widget_class == 'Listbox':
                widget.configure(bg=colors['text_bg'], fg=colors['text_fg'],
                               selectbackground=colors['select_bg'], selectforeground=colors['select_fg'])
        except tk.TclError:
            # Some widgets might not support all color options
            pass


class ProgressDialog:
    """Progress dialog for long-running operations."""
    
    def __init__(self, parent, title: str, message: str):
        self.parent = parent
        self.window = tk.Toplevel(parent)
        self.window.title(title)
        self.window.geometry("400x150")
        self.window.transient(parent)
        self.window.grab_set()
        
        # Center the dialog
        self.window.geometry("+{}+{}".format(
            parent.winfo_rootx() + 50,
            parent.winfo_rooty() + 50
        ))
        
        # Progress widgets
        ttk.Label(self.window, text=message).pack(pady=10)
        
        self.progress_var = tk.StringVar(value="Initializing...")
        ttk.Label(self.window, textvariable=self.progress_var).pack(pady=5)
        
        self.progress_bar = ttk.Progressbar(
            self.window, mode='determinate', length=300
        )
        self.progress_bar.pack(pady=10)
        
        # Cancel button
        self.cancel_button = ttk.Button(
            self.window, text="Cancel", command=self.cancel
        )
        self.cancel_button.pack(pady=5)
        
        self.cancelled = False
        
    def update(self, current: int, total: int, message: str = ""):
        """Update progress."""
        if total > 0:
            progress = (current / total) * 100
            self.progress_bar['value'] = progress
        
        if message:
            self.progress_var.set(message)
        
        self.window.update_idletasks()
    
    def cancel(self):
        """Cancel the operation."""
        self.cancelled = True
        self.window.destroy()
    
    def close(self):
        """Close the dialog."""
        if self.window.winfo_exists():
            self.window.destroy()


class ConfigDialog:
    """Configuration dialog for editing settings."""
    
    def __init__(self, parent, config_manager: ConfigManager):
        self.parent = parent
        self.config_manager = config_manager
        self.config = config_manager.config.copy()
        
        # Create dialog window
        self.window = tk.Toplevel(parent)
        self.window.title("Configuration Settings")
        self.window.geometry("600x500")
        self.window.transient(parent)
        self.window.grab_set()
        
        # Create notebook for tabs
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Create tabs
        self.create_general_tab(notebook)
        self.create_paths_tab(notebook)
        self.create_compression_tab(notebook)
        self.create_performance_tab(notebook)
        
        # Buttons frame
        button_frame = ttk.Frame(self.window)
        button_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(button_frame, text="Save", command=self.save).pack(side='right', padx=5)
        ttk.Button(button_frame, text="Cancel", command=self.cancel).pack(side='right', padx=5)
        ttk.Button(button_frame, text="Reset to Defaults", command=self.reset_defaults).pack(side='left', padx=5)
        
    def create_general_tab(self, notebook):
        """Create general settings tab."""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="General")
        
        # Min file size
        ttk.Label(frame, text="Minimum File Size (GB):").grid(row=0, column=0, sticky='w', padx=5, pady=5)
        self.min_size_var = tk.DoubleVar(value=self.config['general']['min_file_size_gb'])
        ttk.Entry(frame, textvariable=self.min_size_var, width=10).grid(row=0, column=1, padx=5, pady=5)
        
        # Max retries
        ttk.Label(frame, text="Max Retries:").grid(row=1, column=0, sticky='w', padx=5, pady=5)
        self.max_retries_var = tk.IntVar(value=self.config['general']['max_retries'])
        ttk.Entry(frame, textvariable=self.max_retries_var, width=10).grid(row=1, column=1, padx=5, pady=5)
        
        # Show progress
        self.show_progress_var = tk.BooleanVar(value=self.config['general']['show_progress'])
        ttk.Checkbutton(frame, text="Show Progress", variable=self.show_progress_var).grid(row=2, column=0, columnspan=2, sticky='w', padx=5, pady=5)
        
        # Verbose logging
        self.verbose_var = tk.BooleanVar(value=self.config['general']['verbose_logging'])
        ttk.Checkbutton(frame, text="Verbose Logging", variable=self.verbose_var).grid(row=3, column=0, columnspan=2, sticky='w', padx=5, pady=5)
    
    def create_paths_tab(self, notebook):
        """Create paths settings tab."""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Paths")
        
        # Include network drives
        self.include_network_var = tk.BooleanVar(value=self.config['paths']['include_network'])
        ttk.Checkbutton(frame, text="Include Network Drives", variable=self.include_network_var).grid(row=0, column=0, sticky='w', padx=5, pady=5)
        
        # Include removable drives
        self.include_removable_var = tk.BooleanVar(value=self.config['paths']['include_removable'])
        ttk.Checkbutton(frame, text="Include Removable Drives", variable=self.include_removable_var).grid(row=1, column=0, sticky='w', padx=5, pady=5)
        
        # Exclude paths
        ttk.Label(frame, text="Exclude Paths (one per line):").grid(row=2, column=0, sticky='nw', padx=5, pady=5)
        self.exclude_paths_text = scrolledtext.ScrolledText(frame, width=50, height=10)
        self.exclude_paths_text.grid(row=3, column=0, columnspan=2, padx=5, pady=5, sticky='ew')
        
        # Fill exclude paths
        exclude_paths = '\\n'.join(self.config['paths']['exclude_paths'])
        self.exclude_paths_text.insert('1.0', exclude_paths)
    
    def create_compression_tab(self, notebook):
        """Create compression settings tab."""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Compression")
        
        # Preferred method
        ttk.Label(frame, text="Preferred Method:").grid(row=0, column=0, sticky='w', padx=5, pady=5)
        self.method_var = tk.StringVar(value=self.config['compression']['preferred_method'])
        method_combo = ttk.Combobox(frame, textvariable=self.method_var, values=['auto', 'optimize_vhd', 'diskpart'])
        method_combo.grid(row=0, column=1, padx=5, pady=5)
        
        # Create backup by default
        self.backup_var = tk.BooleanVar(value=self.config['compression']['create_backup_by_default'])
        ttk.Checkbutton(frame, text="Create Backup by Default", variable=self.backup_var).grid(row=1, column=0, columnspan=2, sticky='w', padx=5, pady=5)
        
        # Prefer hardlinks
        self.hardlinks_var = tk.BooleanVar(value=self.config['compression']['prefer_hardlinks'])
        ttk.Checkbutton(frame, text="Prefer Hardlinks for Backups", variable=self.hardlinks_var).grid(row=2, column=0, columnspan=2, sticky='w', padx=5, pady=5)
        
        # Backup retention hours
        ttk.Label(frame, text="Backup Retention (hours):").grid(row=3, column=0, sticky='w', padx=5, pady=5)
        self.retention_var = tk.IntVar(value=self.config['compression']['backup_retention_hours'])
        ttk.Entry(frame, textvariable=self.retention_var, width=10).grid(row=3, column=1, padx=5, pady=5)
    
    def create_performance_tab(self, notebook):
        """Create performance settings tab."""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Performance")
        
        # Enable parallel
        self.parallel_var = tk.BooleanVar(value=self.config['performance']['enable_parallel'])
        ttk.Checkbutton(frame, text="Enable Parallel Processing", variable=self.parallel_var).grid(row=0, column=0, columnspan=2, sticky='w', padx=5, pady=5)
        
        # Max parallel jobs
        ttk.Label(frame, text="Max Parallel Jobs:").grid(row=1, column=0, sticky='w', padx=5, pady=5)
        self.max_jobs_var = tk.IntVar(value=self.config['performance']['max_parallel_jobs'])
        ttk.Entry(frame, textvariable=self.max_jobs_var, width=10).grid(row=1, column=1, padx=5, pady=5)
        
        # I/O throttle delay
        ttk.Label(frame, text="I/O Throttle Delay (ms):").grid(row=2, column=0, sticky='w', padx=5, pady=5)
        self.throttle_var = tk.IntVar(value=self.config['performance']['io_throttle_delay'])
        ttk.Entry(frame, textvariable=self.throttle_var, width=10).grid(row=2, column=1, padx=5, pady=5)
    
    def save(self):
        """Save configuration."""
        try:
            # Update config from GUI
            self.config['general']['min_file_size_gb'] = self.min_size_var.get()
            self.config['general']['max_retries'] = self.max_retries_var.get()
            self.config['general']['show_progress'] = self.show_progress_var.get()
            self.config['general']['verbose_logging'] = self.verbose_var.get()
            
            self.config['paths']['include_network'] = self.include_network_var.get()
            self.config['paths']['include_removable'] = self.include_removable_var.get()
            
            # Parse exclude paths
            exclude_text = self.exclude_paths_text.get('1.0', 'end-1c')
            exclude_paths = [line.strip() for line in exclude_text.split('\\n') if line.strip()]
            self.config['paths']['exclude_paths'] = exclude_paths
            
            self.config['compression']['preferred_method'] = self.method_var.get()
            self.config['compression']['create_backup_by_default'] = self.backup_var.get()
            self.config['compression']['prefer_hardlinks'] = self.hardlinks_var.get()
            self.config['compression']['backup_retention_hours'] = self.retention_var.get()
            
            self.config['performance']['enable_parallel'] = self.parallel_var.get()
            self.config['performance']['max_parallel_jobs'] = self.max_jobs_var.get()
            self.config['performance']['io_throttle_delay'] = self.throttle_var.get()
            
            # Update config manager
            self.config_manager.config = self.config
            self.config_manager.save()
            
            messagebox.showinfo("Success", "Configuration saved successfully!")
            self.window.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save configuration: {e}")
    
    def cancel(self):
        """Cancel configuration changes."""
        self.window.destroy()
    
    def reset_defaults(self):
        """Reset to default configuration."""
        if messagebox.askyesno("Confirm", "Reset all settings to defaults?"):
            from src.utils.config import get_default_config
            self.config = get_default_config()
            
            # Update GUI elements
            self.min_size_var.set(self.config['general']['min_file_size_gb'])
            self.max_retries_var.set(self.config['general']['max_retries'])
            self.show_progress_var.set(self.config['general']['show_progress'])
            self.verbose_var.set(self.config['general']['verbose_logging'])
            
            self.include_network_var.set(self.config['paths']['include_network'])
            self.include_removable_var.set(self.config['paths']['include_removable'])
            
            exclude_paths = '\\n'.join(self.config['paths']['exclude_paths'])
            self.exclude_paths_text.delete('1.0', 'end')
            self.exclude_paths_text.insert('1.0', exclude_paths)
            
            self.method_var.set(self.config['compression']['preferred_method'])
            self.backup_var.set(self.config['compression']['create_backup_by_default'])
            self.hardlinks_var.set(self.config['compression']['prefer_hardlinks'])
            self.retention_var.set(self.config['compression']['backup_retention_hours'])
            
            self.parallel_var.set(self.config['performance']['enable_parallel'])
            self.max_jobs_var.set(self.config['performance']['max_parallel_jobs'])
            self.throttle_var.set(self.config['performance']['io_throttle_delay'])


class TkinterGUI:
    """Main tkinter GUI application."""
    
    def __init__(self, app: VHDXCompressionTool):
        self.app = app
        self.logger = app.logger
        
        # Configuration manager
        config_path = Path.cwd() / 'config' / 'settings.yaml'
        self.config_manager = ConfigManager(config_path)
        self.config_manager.load()
        
        # Update app config
        self.app.config = self.config_manager.config
        
        # Theme manager
        self.theme_manager = ThemeManager()
        theme_preference = self.config_manager.get('gui.theme', 'system')
        if theme_preference != 'system':
            self.theme_manager.set_theme(theme_preference)
        
        # Threading
        self.message_queue = queue.Queue()
        self.worker_thread = None
        
        # Data
        self.discovered_files: List[VHDXFile] = []
        self.compression_results: List[CompressionResult] = []
        
        # Create GUI
        self.setup_gui()
        
        # Set up callbacks
        self.app.set_progress_callback(self.update_progress)
        self.app.set_status_callback(self.update_status)
        
        # Start message processing
        self.root.after(100, self.process_messages)
    
    def setup_gui(self):
        """Create the main GUI."""
        self.root = tk.Tk()
        self.root.title("VHDX Compression Tool")
        
        # Set window size from config
        width = self.config_manager.get('gui.window_size.width', 800)
        height = self.config_manager.get('gui.window_size.height', 600)
        self.root.geometry(f"{width}x{height}")
        
        # Apply theme
        self.apply_theme()
        
        # Configure styles
        style = ttk.Style()
        theme_colors = self.theme_manager.get_theme_colors()
        
        # Configure ttk styles for current theme
        if self.theme_manager.current_theme == 'dark':
            style.theme_use('clam')  # Use clam theme as base for dark mode
            style.configure('TFrame', background=theme_colors['frame_bg'])
            style.configure('TLabel', background=theme_colors['bg'], foreground=theme_colors['fg'])
            style.configure('TButton', background=theme_colors['button_bg'], foreground=theme_colors['button_fg'])
            style.configure('TEntry', background=theme_colors['entry_bg'], foreground=theme_colors['entry_fg'])
            style.configure('TNotebook', background=theme_colors['frame_bg'])
            style.configure('TNotebook.Tab', background=theme_colors['button_bg'], foreground=theme_colors['button_fg'])
        else:
            # Use default theme for light mode
            try:
                style.theme_use('winnative' if platform.system() == 'Windows' else 'default')
            except:
                pass  # Use default theme if platform-specific theme fails
        
        # Create menu
        self.create_menu()
        
        # Create main layout
        self.create_main_layout()
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief='sunken')
        status_bar.pack(side='bottom', fill='x')
    
    def create_menu(self):
        """Create application menu."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Load Configuration...", command=self.load_config)
        file_menu.add_command(label="Save Configuration...", command=self.save_config)
        file_menu.add_separator()
        file_menu.add_command(label="Manage Profiles...", command=self.manage_profiles)
        file_menu.add_separator()
        file_menu.add_command(label="Export Results...", command=self.export_results)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        # Tools menu
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Tools", menu=tools_menu)
        tools_menu.add_command(label="Settings...", command=self.show_settings)
        tools_menu.add_command(label="View Logs...", command=self.show_logs)
        tools_menu.add_separator()
        tools_menu.add_command(label="Clear Results", command=self.clear_results)
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="View", menu=view_menu)
        
        # Theme submenu
        theme_menu = tk.Menu(view_menu, tearoff=0)
        view_menu.add_cascade(label="Theme", menu=theme_menu)
        theme_menu.add_command(label="System Default", command=lambda: self.change_theme('system'))
        theme_menu.add_command(label="Light", command=lambda: self.change_theme('light'))
        theme_menu.add_command(label="Dark", command=lambda: self.change_theme('dark'))
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)
    
    def create_main_layout(self):
        """Create main application layout."""
        # Main paned window
        paned = ttk.PanedWindow(self.root, orient='vertical')
        paned.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Control panel
        control_frame = ttk.LabelFrame(paned, text="Controls", padding=10)
        paned.add(control_frame, weight=0)
        
        # Buttons
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(fill='x')
        
        ttk.Button(button_frame, text="Scan Files", command=self.scan_files).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Compress Files", command=self.compress_files).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Dry Run", command=self.dry_run).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Stop", command=self.stop_operation, state='disabled').pack(side='left', padx=5)
        
        # Progress frame
        progress_frame = ttk.Frame(control_frame)
        progress_frame.pack(fill='x', pady=(10, 0))
        
        ttk.Label(progress_frame, text="Progress:").pack(side='left')
        self.progress_var = tk.StringVar(value="Ready")
        ttk.Label(progress_frame, textvariable=self.progress_var).pack(side='left', padx=(10, 0))
        
        self.progress_bar = ttk.Progressbar(progress_frame, mode='determinate')
        self.progress_bar.pack(side='right', fill='x', expand=True, padx=(10, 0))
        
        # Results notebook
        self.notebook = ttk.Notebook(paned)
        paned.add(self.notebook, weight=1)
        
        # Files tab
        self.create_files_tab()
        
        # Results tab  
        self.create_results_tab()
        
        # Statistics tab
        self.create_statistics_tab()
        
        # Logs tab
        self.create_logs_tab()
    
    def create_files_tab(self):
        """Create discovered files tab."""
        files_frame = ttk.Frame(self.notebook)
        self.notebook.add(files_frame, text="Discovered Files")
        
        # Files treeview
        columns = ("Name", "Size (GB)", "In Use", "Path")
        self.files_tree = ttk.Treeview(files_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.files_tree.heading(col, text=col)
            if col == "Name":
                self.files_tree.column(col, width=200)
            elif col == "Size (GB)":
                self.files_tree.column(col, width=80)
            elif col == "In Use":
                self.files_tree.column(col, width=60)
            else:
                self.files_tree.column(col, width=300)
        
        # Scrollbars
        v_scrollbar = ttk.Scrollbar(files_frame, orient='vertical', command=self.files_tree.yview)
        h_scrollbar = ttk.Scrollbar(files_frame, orient='horizontal', command=self.files_tree.xview)
        self.files_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Pack treeview and scrollbars
        self.files_tree.pack(side='left', fill='both', expand=True)
        v_scrollbar.pack(side='right', fill='y')
        h_scrollbar.pack(side='bottom', fill='x')
        
        # Files summary
        self.files_summary_var = tk.StringVar(value="No files discovered")
        ttk.Label(files_frame, textvariable=self.files_summary_var).pack(side='bottom', pady=5)
    
    def create_results_tab(self):
        """Create compression results tab."""
        results_frame = ttk.Frame(self.notebook)
        self.notebook.add(results_frame, text="Results")
        
        # Results treeview
        columns = ("Name", "Status", "Size Before", "Size After", "Saved", "Method")
        self.results_tree = ttk.Treeview(results_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.results_tree.heading(col, text=col)
            self.results_tree.column(col, width=100)
        
        # Scrollbars
        v_scrollbar = ttk.Scrollbar(results_frame, orient='vertical', command=self.results_tree.yview)
        h_scrollbar = ttk.Scrollbar(results_frame, orient='horizontal', command=self.results_tree.xview)
        self.results_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Pack
        self.results_tree.pack(side='left', fill='both', expand=True)
        v_scrollbar.pack(side='right', fill='y')
        h_scrollbar.pack(side='bottom', fill='x')
        
        # Results summary
        self.results_summary_var = tk.StringVar(value="No results")
        ttk.Label(results_frame, textvariable=self.results_summary_var).pack(side='bottom', pady=5)
    
    def create_statistics_tab(self):
        """Create statistics tab."""
        stats_frame = ttk.Frame(self.notebook)
        self.notebook.add(stats_frame, text="Statistics")
        
        # Statistics display
        self.stats_text = scrolledtext.ScrolledText(stats_frame, height=20, state='disabled')
        self.stats_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Refresh button
        ttk.Button(stats_frame, text="Refresh Statistics", command=self.refresh_statistics).pack(pady=5)
    
    def create_logs_tab(self):
        """Create logs tab."""
        logs_frame = ttk.Frame(self.notebook)
        self.notebook.add(logs_frame, text="Logs")
        
        # Log display
        self.log_text = scrolledtext.ScrolledText(logs_frame, height=20, state='disabled')
        self.log_text.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Log controls
        log_controls = ttk.Frame(logs_frame)
        log_controls.pack(fill='x', padx=5, pady=5)
        
        ttk.Button(log_controls, text="Clear Logs", command=self.clear_logs).pack(side='left', padx=5)
        ttk.Button(log_controls, text="Save Logs...", command=self.save_logs).pack(side='left', padx=5)
        
        # Set up log handler
        from src.utils.logger import add_gui_handler
        self.log_handler = add_gui_handler(self.logger, self.append_log)
    
    def scan_files(self):
        """Start file scanning in background thread."""
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showwarning("Warning", "Another operation is already running")
            return
        
        self.clear_files()
        self.update_status("Scanning for VHDX files...")
        
        self.worker_thread = threading.Thread(target=self._scan_files_worker)
        self.worker_thread.daemon = True
        self.worker_thread.start()
    
    def _scan_files_worker(self):
        """Worker thread for scanning files."""
        try:
            files = self.app.discover_vhdx_files()
            self.message_queue.put(('scan_complete', files))
        except Exception as e:
            self.message_queue.put(('error', f"Scan failed: {e}"))
    
    def compress_files(self):
        """Start compression in background thread."""
        if not self.discovered_files:
            messagebox.showinfo("Info", "No files discovered. Please scan for files first.")
            return
        
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showwarning("Warning", "Another operation is already running")
            return
        
        # Confirmation dialog
        total_size = sum(f.size_gb for f in self.discovered_files)
        message = f"Compress {len(self.discovered_files)} files ({total_size:.2f} GB total)?\\n\\n"
        
        if self.app.config['compression']['create_backup_by_default']:
            message += "[WARN]️ Backups will be created\\n"
        else:
            message += "[WARN]️ No backups will be created\\n"
        
        message += "This operation cannot be undone!"
        
        if not messagebox.askyesno("Confirm Compression", message):
            return
        
        self.clear_results()
        self.update_status("Compressing VHDX files...")
        
        self.worker_thread = threading.Thread(
            target=self._compress_files_worker, 
            args=(False,)
        )
        self.worker_thread.daemon = True
        self.worker_thread.start()
    
    def dry_run(self):
        """Start dry run compression."""
        if not self.discovered_files:
            messagebox.showinfo("Info", "No files discovered. Please scan for files first.")
            return
        
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showwarning("Warning", "Another operation is already running")
            return
        
        self.clear_results()
        self.update_status("Running compression simulation...")
        
        self.worker_thread = threading.Thread(
            target=self._compress_files_worker,
            args=(True,)
        )
        self.worker_thread.daemon = True
        self.worker_thread.start()
    
    def _compress_files_worker(self, dry_run: bool):
        """Worker thread for compressing files."""
        try:
            results = self.app.compress_vhdx_files(self.discovered_files, dry_run=dry_run)
            self.message_queue.put(('compress_complete', results))
        except Exception as e:
            self.message_queue.put(('error', f"Compression failed: {e}"))
    
    def stop_operation(self):
        """Stop current operation."""
        if hasattr(self.app, 'signal_handler'):
            self.app.signal_handler.shutdown_event.set()
        self.update_status("Stopping operation...")
    
    def update_progress(self, current: int, total: int, message: str = ""):
        """Update progress from worker thread."""
        self.message_queue.put(('progress', (current, total, message)))
    
    def update_status(self, message: str):
        """Update status from worker thread."""
        self.message_queue.put(('status', message))
    
    def append_log(self, level: str, message: str):
        """Append log message from logger."""
        self.message_queue.put(('log', (level, message)))
    
    def process_messages(self):
        """Process messages from worker threads."""
        try:
            while True:
                message_type, data = self.message_queue.get_nowait()
                
                if message_type == 'progress':
                    current, total, message = data
                    if total > 0:
                        progress = (current / total) * 100
                        self.progress_bar['value'] = progress
                    
                    if message:
                        self.progress_var.set(message)
                
                elif message_type == 'status':
                    self.status_var.set(data)
                
                elif message_type == 'log':
                    level, message = data
                    timestamp = time.strftime("%H:%M:%S")
                    log_line = f"[{timestamp}] {level}: {message}\\n"
                    
                    self.log_text.config(state='normal')
                    self.log_text.insert('end', log_line)
                    self.log_text.see('end')
                    self.log_text.config(state='disabled')
                
                elif message_type == 'scan_complete':
                    self.discovered_files = data
                    self.update_files_display()
                    self.update_status(f"Found {len(data)} VHDX files")
                    self.progress_bar['value'] = 0
                
                elif message_type == 'compress_complete':
                    self.compression_results = data
                    self.update_results_display()
                    successful = len([r for r in data if r.success])
                    self.update_status(f"Compression complete: {successful}/{len(data)} successful")
                    self.progress_bar['value'] = 0
                
                elif message_type == 'error':
                    messagebox.showerror("Error", data)
                    self.update_status("Error occurred")
                    self.progress_bar['value'] = 0
        
        except queue.Empty:
            pass
        
        # Schedule next check
        self.root.after(100, self.process_messages)
    
    def update_files_display(self):
        """Update files treeview with discovered files."""
        # Clear existing items
        for item in self.files_tree.get_children():
            self.files_tree.delete(item)
        
        # Add files
        for file in self.discovered_files:
            in_use = "Yes" if file.is_in_use else "No"
            self.files_tree.insert('', 'end', values=(
                file.path.name,
                f"{file.size_gb:.2f}",
                in_use,
                str(file.path)
            ))
        
        # Update summary
        total_size = sum(f.size_gb for f in self.discovered_files)
        self.files_summary_var.set(
            f"{len(self.discovered_files)} files, {total_size:.2f} GB total"
        )
    
    def update_results_display(self):
        """Update results treeview with compression results."""
        # Clear existing items
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        
        # Add results
        for result in self.compression_results:
            status = "[PASS] Success" if result.success else "[FAIL] Failed"
            size_before = f"{result.size_before / (1024**2):.1f} MB"
            size_after = f"{result.size_after / (1024**2):.1f} MB"
            saved = f"{result.space_saved_mb:.1f} MB" if result.success else "N/A"
            
            self.results_tree.insert('', 'end', values=(
                result.file_path.name,
                status,
                size_before,
                size_after,
                saved,
                result.compression_method
            ))
        
        # Update summary
        successful = len([r for r in self.compression_results if r.success])
        failed = len(self.compression_results) - successful
        total_saved = sum(r.space_saved_mb for r in self.compression_results if r.success)
        
        self.results_summary_var.set(
            f"{successful} successful, {failed} failed, {total_saved:.1f} MB saved"
        )
        
        # Update statistics
        self.refresh_statistics()
    
    def refresh_statistics(self):
        """Refresh statistics display."""
        stats = self.app.get_statistics()
        
        stats_text = f"""VHDX Compression Statistics
{'='*40}

Files Processed: {stats['files_processed']}
Successful: {stats['files_successful']}
Failed: {stats['files_failed']}
Success Rate: {(stats['files_successful'] / max(1, stats['files_processed']) * 100):.1f}%

Total Space Saved: {stats['total_space_saved_mb']:.2f} MB
Average Compression: {stats['average_compression_ratio']:.1f}%

Current Session:
Discovered Files: {len(self.discovered_files)}
"""
        
        if self.discovered_files:
            total_size = sum(f.size_gb for f in self.discovered_files)
            stats_text += f"Total Size: {total_size:.2f} GB\\n"
            
            in_use_count = len([f for f in self.discovered_files if f.is_in_use])
            stats_text += f"Files In Use: {in_use_count}\\n"
        
        self.stats_text.config(state='normal')
        self.stats_text.delete('1.0', 'end')
        self.stats_text.insert('1.0', stats_text)
        self.stats_text.config(state='disabled')
    
    def clear_files(self):
        """Clear discovered files."""
        self.discovered_files.clear()
        for item in self.files_tree.get_children():
            self.files_tree.delete(item)
        self.files_summary_var.set("No files discovered")
    
    def clear_results(self):
        """Clear compression results."""
        self.compression_results.clear()
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.results_summary_var.set("No results")
    
    def clear_logs(self):
        """Clear log display."""
        self.log_text.config(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.config(state='disabled')
    
    def show_settings(self):
        """Show settings dialog."""
        ConfigDialog(self.root, self.config_manager)
    
    def load_config(self):
        """Load configuration from file."""
        filename = filedialog.askopenfilename(
            title="Load Configuration",
            filetypes=[("YAML files", "*.yaml"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                self.config_manager.config_path = Path(filename)
                self.config_manager.load()
                self.app.config = self.config_manager.config
                messagebox.showinfo("Success", "Configuration loaded successfully!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load configuration: {e}")
    
    def save_config(self):
        """Save configuration to file."""
        filename = filedialog.asksaveasfilename(
            title="Save Configuration",
            defaultextension=".yaml",
            filetypes=[("YAML files", "*.yaml"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                save_config(self.config_manager.config, Path(filename))
                messagebox.showinfo("Success", "Configuration saved successfully!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save configuration: {e}")
    
    def manage_profiles(self):
        """Open profile management dialog."""
        ProfileManagerDialog(self.root, self.config_manager)
    
    def export_results(self):
        """Export results to file."""
        if not self.compression_results:
            messagebox.showinfo("Info", "No results to export")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Export Results",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                import csv
                with open(filename, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        "File Name", "Path", "Status", "Size Before (MB)", 
                        "Size After (MB)", "Space Saved (MB)", "Compression Ratio (%)",
                        "Method", "Duration (s)", "Error"
                    ])
                    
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
                
                messagebox.showinfo("Success", f"Results exported to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to export results: {e}")
    
    def save_logs(self):
        """Save logs to file."""
        filename = filedialog.asksaveasfilename(
            title="Save Logs",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                log_content = self.log_text.get('1.0', 'end-1c')
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(log_content)
                
                messagebox.showinfo("Success", f"Logs saved to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save logs: {e}")
    
    def show_logs(self):
        """Show logs in a separate window."""
        log_window = tk.Toplevel(self.root)
        log_window.title("Application Logs")
        log_window.geometry("600x400")
        
        log_display = scrolledtext.ScrolledText(log_window, state='disabled')
        log_display.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Copy current logs
        log_content = self.log_text.get('1.0', 'end-1c')
        log_display.config(state='normal')
        log_display.insert('1.0', log_content)
        log_display.config(state='disabled')
    
    def show_about(self):
        """Show about dialog."""
        about_text = """VHDX Compression Tool
Version 2.0.0

Enterprise-ready VHDX file compression utility with GUI and CLI interfaces.

Features:
* Automatic VHDX file discovery
* Safe VM management
* Multiple compression methods
* Cross-platform support
* Comprehensive logging

(c) 2024 VHDX Compression Tool Project
"""
        messagebox.showinfo("About", about_text)
    
    def apply_theme(self):
        """Apply the current theme to all widgets."""
        colors = self.theme_manager.get_theme_colors()
        
        # Configure main window background
        self.root.configure(bg=colors['bg'])
        
        # Apply theme to all child widgets recursively
        self._apply_theme_to_widget(self.root, colors)
        
        # Configure ttk style
        style = ttk.Style()
        style.theme_use('clam')  # Use clam theme as base
        
        # Configure ttk widget styles
        style.configure('TLabel', 
                       background=colors['bg'],
                       foreground=colors['fg'])
        
        style.configure('TButton',
                       background=colors['button_bg'],
                       foreground=colors['button_fg'],
                       borderwidth=1,
                       focuscolor='none')
        
        style.map('TButton',
                 background=[('active', colors['button_hover']),
                           ('pressed', colors['button_pressed'])])
        
        style.configure('TFrame',
                       background=colors['bg'],
                       borderwidth=1,
                       relief='solid')
        
        style.configure('TEntry',
                       fieldbackground=colors['entry_bg'],
                       foreground=colors['fg'],
                       borderwidth=1)
        
        style.configure('TCombobox',
                       fieldbackground=colors['entry_bg'],
                       foreground=colors['fg'],
                       borderwidth=1)
        
        style.configure('TCheckbutton',
                       background=colors['bg'],
                       foreground=colors['fg'])
        
        style.configure('TProgressbar',
                       background=colors['progress_bg'],
                       troughcolor=colors['progress_trough'])
        
        # Apply to Treeview
        style.configure('Treeview',
                       background=colors['treeview_bg'],
                       foreground=colors['fg'],
                       fieldbackground=colors['treeview_bg'])
        
        style.configure('Treeview.Heading',
                       background=colors['treeview_header'],
                       foreground=colors['fg'])
        
    def _apply_theme_to_widget(self, widget, colors):
        """Recursively apply theme to widget and its children."""
        widget_class = widget.winfo_class()
        
        try:
            if widget_class in ['Frame', 'Toplevel']:
                widget.configure(bg=colors['bg'])
            elif widget_class == 'Label':
                widget.configure(bg=colors['bg'], fg=colors['fg'])
            elif widget_class == 'Button':
                widget.configure(
                    bg=colors['button_bg'], 
                    fg=colors['button_fg'],
                    activebackground=colors['button_hover'],
                    activeforeground=colors['button_fg']
                )
            elif widget_class == 'Entry':
                widget.configure(
                    bg=colors['entry_bg'], 
                    fg=colors['fg'],
                    insertbackground=colors['fg']
                )
            elif widget_class == 'Text':
                widget.configure(
                    bg=colors['text_bg'], 
                    fg=colors['fg'],
                    insertbackground=colors['fg']
                )
            elif widget_class == 'Listbox':
                widget.configure(
                    bg=colors['listbox_bg'], 
                    fg=colors['fg'],
                    selectbackground=colors['select_bg']
                )
            elif widget_class == 'Checkbutton':
                widget.configure(
                    bg=colors['bg'], 
                    fg=colors['fg'],
                    activebackground=colors['bg'],
                    activeforeground=colors['fg'],
                    selectcolor=colors['entry_bg']
                )
            elif widget_class == 'Menu':
                widget.configure(
                    bg=colors['menu_bg'],
                    fg=colors['fg'],
                    activebackground=colors['select_bg'],
                    activeforeground=colors['fg']
                )
        except tk.TclError:
            # Some widgets might not support certain configure options
            pass
        
        # Recursively apply to children
        for child in widget.winfo_children():
            self._apply_theme_to_widget(child, colors)
    
    def change_theme(self, theme_name):
        """Change the application theme."""
        if theme_name == 'system':
            self.theme_manager.use_system_theme = True
            self.theme_manager.manual_theme = None
        else:
            self.theme_manager.use_system_theme = False
            self.theme_manager.manual_theme = theme_name
        
        # Reapply theme
        self.apply_theme()
        
        # Save theme preference to settings file
        try:
            import configparser
            settings_path = Path("config/settings.ini")
            config = configparser.ConfigParser()
            
            # Load existing settings or create new ones
            if settings_path.exists():
                config.read(settings_path)
            
            # Ensure appearance section exists
            if 'appearance' not in config:
                config.add_section('appearance')
            
            # Save theme preference
            config.set('appearance', 'theme', theme_name)
            
            # Write to file
            settings_path.parent.mkdir(exist_ok=True)
            with open(settings_path, 'w') as f:
                config.write(f)
                
        except Exception as e:
            print(f"Warning: Could not save theme preference: {e}")
    
    def run(self):
        """Run the GUI application."""
        # Apply theme before showing window
        self.apply_theme()
        
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            pass
        finally:
            # Cleanup
            if hasattr(self, 'log_handler') and self.log_handler:
                self.logger.removeHandler(self.log_handler)


class ProfileManagerDialog:
    """Dialog for managing configuration profiles."""
    
    def __init__(self, parent, config_manager: ConfigManager):
        self.parent = parent
        self.config_manager = config_manager
        self.current_profiles = {'public': [], 'private': []}
        
        # Create dialog window
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Profile Manager")
        self.dialog.geometry("600x500")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Center the dialog
        self.dialog.geometry("+{}+{}".format(
            parent.winfo_rootx() + 50,
            parent.winfo_rooty() + 50
        ))
        
        self.create_widgets()
        self.refresh_profiles()
    
    def create_widgets(self):
        """Create dialog widgets."""
        # Main frame
        main_frame = ttk.Frame(self.dialog, padding="10")
        main_frame.grid(row=0, column=0, sticky='nsew')
        
        self.dialog.grid_rowconfigure(0, weight=1)
        self.dialog.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)
        main_frame.grid_columnconfigure(0, weight=1)
        
        # Title
        ttk.Label(main_frame, text="Configuration Profile Manager", 
                  font=('TkDefaultFont', 12, 'bold')).grid(row=0, column=0, columnspan=2, pady=(0, 10))
        
        # Profile list frame
        list_frame = ttk.Frame(main_frame)
        list_frame.grid(row=1, column=0, columnspan=2, sticky='nsew', pady=(0, 10))
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)
        
        # Treeview for profiles
        columns = ('Name', 'Type', 'Description')
        self.profile_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.profile_tree.heading(col, text=col)
            self.profile_tree.column(col, width=150)
        
        # Scrollbar for treeview
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.profile_tree.yview)
        self.profile_tree.configure(yscrollcommand=scrollbar.set)
        
        self.profile_tree.grid(row=0, column=0, sticky='nsew')
        scrollbar.grid(row=0, column=1, sticky='ns')
        
        # Button frame
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, sticky='ew')
        
        # Buttons
        ttk.Button(button_frame, text="Load Profile", command=self.load_profile).pack(side='left', padx=(0, 5))
        ttk.Button(button_frame, text="Create New", command=self.create_profile).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Duplicate", command=self.duplicate_profile).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Delete", command=self.delete_profile).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Refresh", command=self.refresh_profiles).pack(side='left', padx=5)
        
        # Close button
        ttk.Button(button_frame, text="Close", command=self.dialog.destroy).pack(side='right')
    
    def refresh_profiles(self):
        """Refresh the profile list."""
        # Clear existing items
        for item in self.profile_tree.get_children():
            self.profile_tree.delete(item)
        
        # Get all profiles
        try:
            self.current_profiles = list_profiles()
            
            # Add public profiles
            for profile_name in self.current_profiles.get('public', []):
                try:
                    profile_config = load_profile(profile_name, False)
                    description = profile_config.get('_metadata', {}).get('description', 'Public profile')
                    self.profile_tree.insert('', 'end', values=(profile_name, 'Public', description))
                except Exception:
                    self.profile_tree.insert('', 'end', values=(profile_name, 'Public', 'Error loading'))
            
            # Add private profiles
            for profile_name in self.current_profiles.get('private', []):
                try:
                    profile_config = load_profile(profile_name, True)
                    description = profile_config.get('_metadata', {}).get('description', 'Private profile')
                    self.profile_tree.insert('', 'end', values=(profile_name, 'Private', description))
                except Exception:
                    self.profile_tree.insert('', 'end', values=(profile_name, 'Private', 'Error loading'))
                    
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load profiles: {e}")
    
    def get_selected_profile(self):
        """Get the currently selected profile."""
        selection = self.profile_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a profile first.")
            return None
        
        item = self.profile_tree.item(selection[0])
        values = item['values']
        return {
            'name': values[0],
            'is_private': values[1] == 'Private',
            'description': values[2]
        }
    
    def load_profile(self):
        """Load the selected profile."""
        profile_info = self.get_selected_profile()
        if not profile_info:
            return
        
        try:
            # Load the profile configuration
            profile_config = load_profile(profile_info['name'], profile_info['is_private'])
            
            # Update the config manager
            self.config_manager.config = profile_config
            self.config_manager.save()
            
            messagebox.showinfo("Success", f"Profile '{profile_info['name']}' loaded successfully!")
            self.dialog.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load profile: {e}")
    
    def create_profile(self):
        """Create a new profile."""
        CreateProfileDialog(self.dialog, self.config_manager, self.refresh_profiles)
    
    def duplicate_profile(self):
        """Duplicate the selected profile."""
        profile_info = self.get_selected_profile()
        if not profile_info:
            return
        
        DuplicateProfileDialog(self.dialog, profile_info, self.refresh_profiles)
    
    def delete_profile(self):
        """Delete the selected profile."""
        profile_info = self.get_selected_profile()
        if not profile_info:
            return
        
        # Confirm deletion
        result = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete the profile '{profile_info['name']}'?\n"
            f"This action cannot be undone."
        )
        
        if result:
            try:
                delete_profile(profile_info['name'], profile_info['is_private'])
                messagebox.showinfo("Success", f"Profile '{profile_info['name']}' deleted successfully!")
                self.refresh_profiles()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to delete profile: {e}")


class CreateProfileDialog:
    """Dialog for creating a new profile."""
    
    def __init__(self, parent, config_manager: ConfigManager, refresh_callback):
        self.parent = parent
        self.config_manager = config_manager
        self.refresh_callback = refresh_callback
        
        # Create dialog window
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Create New Profile")
        self.dialog.geometry("400x300")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Center the dialog
        self.dialog.geometry("+{}+{}".format(
            parent.winfo_rootx() + 100,
            parent.winfo_rooty() + 100
        ))
        
        self.create_widgets()
    
    def create_widgets(self):
        """Create dialog widgets."""
        # Main frame
        main_frame = ttk.Frame(self.dialog, padding="20")
        main_frame.pack(fill='both', expand=True)
        
        # Title
        ttk.Label(main_frame, text="Create New Configuration Profile", 
                  font=('TkDefaultFont', 12, 'bold')).pack(pady=(0, 20))
        
        # Profile name
        ttk.Label(main_frame, text="Profile Name:").pack(anchor='w')
        self.name_var = tk.StringVar()
        name_entry = ttk.Entry(main_frame, textvariable=self.name_var, width=40)
        name_entry.pack(fill='x', pady=(0, 10))
        name_entry.focus()
        
        # Description
        ttk.Label(main_frame, text="Description:").pack(anchor='w')
        self.desc_var = tk.StringVar()
        desc_entry = ttk.Entry(main_frame, textvariable=self.desc_var, width=40)
        desc_entry.pack(fill='x', pady=(0, 10))
        
        # Profile type
        ttk.Label(main_frame, text="Profile Type:").pack(anchor='w')
        self.type_var = tk.StringVar(value="public")
        type_frame = ttk.Frame(main_frame)
        type_frame.pack(fill='x', pady=(0, 20))
        
        ttk.Radiobutton(type_frame, text="Public (Shared)", variable=self.type_var, 
                       value="public").pack(side='left')
        ttk.Radiobutton(type_frame, text="Private (User-specific)", variable=self.type_var, 
                       value="private").pack(side='left', padx=(20, 0))
        
        # Source configuration
        ttk.Label(main_frame, text="Source Configuration:").pack(anchor='w')
        self.source_var = tk.StringVar(value="current")
        source_frame = ttk.Frame(main_frame)
        source_frame.pack(fill='x', pady=(0, 20))
        
        ttk.Radiobutton(source_frame, text="Current Configuration", variable=self.source_var, 
                       value="current").pack(anchor='w')
        ttk.Radiobutton(source_frame, text="Default Configuration", variable=self.source_var, 
                       value="default").pack(anchor='w')
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill='x')
        
        ttk.Button(button_frame, text="Create", command=self.create_profile).pack(side='right', padx=(5, 0))
        ttk.Button(button_frame, text="Cancel", command=self.dialog.destroy).pack(side='right')
    
    def create_profile(self):
        """Create the new profile."""
        name = self.name_var.get().strip()
        description = self.desc_var.get().strip()
        is_private = self.type_var.get() == "private"
        use_current = self.source_var.get() == "current"
        
        if not name:
            messagebox.showerror("Error", "Profile name is required.")
            return
        
        if not name.replace('_', '').replace('-', '').isalnum():
            messagebox.showerror("Error", "Profile name must be alphanumeric (with underscores/hyphens).")
            return
        
        try:
            # Get source configuration
            if use_current:
                source_config = self.config_manager.config.copy()
            else:
                from src.utils.config import get_default_config
                source_config = get_default_config()
            
            # Remove metadata if present
            if '_metadata' in source_config:
                del source_config['_metadata']
            
            # Create the profile
            create_profile(name, source_config, is_private)
            
            messagebox.showinfo("Success", f"Profile '{name}' created successfully!")
            self.refresh_callback()
            self.dialog.destroy()
            
        except FileExistsError:
            messagebox.showerror("Error", f"Profile '{name}' already exists.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create profile: {e}")


class DuplicateProfileDialog:
    """Dialog for duplicating a profile."""
    
    def __init__(self, parent, source_profile_info, refresh_callback):
        self.parent = parent
        self.source_profile_info = source_profile_info
        self.refresh_callback = refresh_callback
        
        # Create dialog window
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Duplicate Profile")
        self.dialog.geometry("400x250")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Center the dialog
        self.dialog.geometry("+{}+{}".format(
            parent.winfo_rootx() + 100,
            parent.winfo_rooty() + 100
        ))
        
        self.create_widgets()
    
    def create_widgets(self):
        """Create dialog widgets."""
        # Main frame
        main_frame = ttk.Frame(self.dialog, padding="20")
        main_frame.pack(fill='both', expand=True)
        
        # Title
        ttk.Label(main_frame, text=f"Duplicate Profile: {self.source_profile_info['name']}", 
                  font=('TkDefaultFont', 12, 'bold')).pack(pady=(0, 20))
        
        # New profile name
        ttk.Label(main_frame, text="New Profile Name:").pack(anchor='w')
        self.name_var = tk.StringVar()
        name_entry = ttk.Entry(main_frame, textvariable=self.name_var, width=40)
        name_entry.pack(fill='x', pady=(0, 10))
        name_entry.focus()
        
        # Target profile type
        ttk.Label(main_frame, text="Target Profile Type:").pack(anchor='w')
        self.type_var = tk.StringVar(value="public")
        type_frame = ttk.Frame(main_frame)
        type_frame.pack(fill='x', pady=(0, 20))
        
        ttk.Radiobutton(type_frame, text="Public (Shared)", variable=self.type_var, 
                       value="public").pack(side='left')
        ttk.Radiobutton(type_frame, text="Private (User-specific)", variable=self.type_var, 
                       value="private").pack(side='left', padx=(20, 0))
        
        # Buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill='x')
        
        ttk.Button(button_frame, text="Duplicate", command=self.duplicate_profile).pack(side='right', padx=(5, 0))
        ttk.Button(button_frame, text="Cancel", command=self.dialog.destroy).pack(side='right')
    
    def duplicate_profile(self):
        """Duplicate the profile."""
        name = self.name_var.get().strip()
        is_private = self.type_var.get() == "private"
        
        if not name:
            messagebox.showerror("Error", "Profile name is required.")
            return
        
        if not name.replace('_', '').replace('-', '').isalnum():
            messagebox.showerror("Error", "Profile name must be alphanumeric (with underscores/hyphens).")
            return
        
        try:
            # Duplicate the profile
            duplicate_profile(
                self.source_profile_info['name'], 
                name,
                self.source_profile_info['is_private'],
                is_private
            )
            
            messagebox.showinfo("Success", f"Profile '{name}' created successfully!")
            self.refresh_callback()
            self.dialog.destroy()
            
        except FileExistsError:
            messagebox.showerror("Error", f"Profile '{name}' already exists.")
        except FileNotFoundError:
            messagebox.showerror("Error", f"Source profile '{self.source_profile_info['name']}' not found.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to duplicate profile: {e}")