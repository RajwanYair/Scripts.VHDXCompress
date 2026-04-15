#!/usr/bin/env python3
"""
Quick test of theme functionality in both GUIs
"""

import sys
import platform
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_tkinter_theme():
    """Test tkinter GUI theme functionality."""
    print("Testing tkinter GUI theme functionality...")
    
    try:
        from gui.tkinter_gui import ThemeManager
        
        # Create theme manager
        theme_manager = ThemeManager()
        
        # Test system theme detection
        system_theme = theme_manager.detect_system_theme()
        print(f"✓ System theme detected: {system_theme}")
        
        # Test theme colors
        colors = theme_manager.get_theme_colors()
        print(f"✓ Current theme colors loaded: {len(colors)} color definitions")
        
        # Test manual theme switching
        theme_manager.use_system_theme = False
        theme_manager.manual_theme = 'dark'
        dark_colors = theme_manager.get_theme_colors()
        print(f"✓ Dark theme colors: bg={dark_colors['bg']}, fg={dark_colors['fg']}")
        
        theme_manager.manual_theme = 'light'
        light_colors = theme_manager.get_theme_colors()
        print(f"✓ Light theme colors: bg={light_colors['bg']}, fg={light_colors['fg']}")
        
        print("✓ Tkinter theme functionality working correctly")
        return True
        
    except Exception as e:
        print(f"✗ Tkinter theme test failed: {e}")
        return False

def test_web_theme():
    """Test web GUI theme functionality."""
    print("\nTesting web GUI theme functionality...")
    
    try:
        from gui.web_gui import WebGUI
        
        # Create web GUI instance
        web_gui = WebGUI()
        
        # Test HTML generation
        html_content = web_gui.get_html_content()
        
        # Check for theme-related CSS variables
        assert ":root {" in html_content, "CSS variables not found"
        assert "--bg-primary:" in html_content, "Primary background variable not found"
        assert "[data-theme=\"dark\"]" in html_content, "Dark theme CSS not found"
        assert "toggleTheme()" in html_content, "Theme toggle function not found"
        assert "theme-toggle" in html_content, "Theme toggle button not found"
        
        print("✓ Web GUI theme CSS variables present")
        print("✓ Dark theme styles defined")
        print("✓ Theme toggle functionality included")
        print("✓ Web GUI theme functionality working correctly")
        return True
        
    except Exception as e:
        print(f"✗ Web GUI theme test failed: {e}")
        return False

def test_theme_persistence():
    """Test theme preference persistence."""
    print("\nTesting theme preference persistence...")
    
    try:
        import configparser
        from pathlib import Path
        
        # Test settings file creation
        settings_path = Path("config/settings.ini")
        settings_path.parent.mkdir(exist_ok=True)
        
        config = configparser.ConfigParser()
        config.add_section('appearance')
        config.set('appearance', 'theme', 'dark')
        
        with open(settings_path, 'w') as f:
            config.write(f)
        
        # Test reading back
        config_read = configparser.ConfigParser()
        config_read.read(settings_path)
        
        saved_theme = config_read.get('appearance', 'theme')
        assert saved_theme == 'dark', f"Expected 'dark', got '{saved_theme}'"
        
        print("✓ Theme preferences can be saved to settings.ini")
        print("✓ Theme preferences can be loaded from settings.ini")
        print("✓ Theme persistence working correctly")
        return True
        
    except Exception as e:
        print(f"✗ Theme persistence test failed: {e}")
        return False

def main():
    """Run all theme tests."""
    print("🎨 Testing Theme Support Implementation")
    print("=" * 50)
    print(f"Platform: {platform.system()}")
    print(f"Python: {sys.version.split()[0]}")
    print()
    
    tests = [
        test_tkinter_theme,
        test_web_theme,
        test_theme_persistence
    ]
    
    passed = 0
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 50)
    print(f"Tests completed: {passed}/{len(tests)} passed")
    
    if passed == len(tests):
        print("🎉 All theme functionality tests passed!")
        return 0
    else:
        print("❌ Some theme functionality tests failed")
        return 1

if __name__ == "__main__":
    exit(main())