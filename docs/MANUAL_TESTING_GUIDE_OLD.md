# Manual Testing Guide for VHDX Compression Tool GUIs

## Overview
This document provides comprehensive manual testing procedures for both the Python (tkinter) desktop GUI and the web-based GUI interfaces of the VHDX Compression Tool.

## Prerequisites
- Windows 10/11 or Linux system
- Python 3.8+ installed
- All project dependencies installed
- Administrative privileges (for VHDX file operations)
- Test VHDX files available (optional but recommended)

## Testing Environment Setup

### 1. Prepare Test Files
```bash
# Create test directory structure
mkdir test_vhdx_files
cd test_vhdx_files

# Note: Creating actual VHDX files requires administrative tools
# For testing purposes, you can create empty files with .vhdx extension
# or use existing VHDX files from Hyper-V/WSL installations
```

### 2. Configuration Backup
```bash
# Backup existing configuration
cp config/settings.yaml config/settings.yaml.backup
```

---

## Python (Tkinter) Desktop GUI Testing

### Test Case 1: Application Launch
**Objective:** Verify the desktop application launches successfully

**Steps:**
1. Navigate to project root directory
2. Run: `python -m gui.tkinter_gui`
3. Verify main window appears
4. Check window title: "VHDX Compression Tool"
5. Verify all UI elements are visible and properly positioned

**Expected Results:**
- Application window opens without errors
- Menu bar with "File" and "Tools" menus visible
- Main interface tabs visible: "Discovery", "Configuration", "Logs"
- Status bar shows "Ready"

### Test Case 2: Menu Functionality
**Objective:** Test all menu items work correctly

**Steps:**
1. Click "File" menu
2. Test each menu item:
   - Load Configuration...
   - Save Configuration...
   - Manage Profiles...
   - Export Results...
   - Exit
3. Click "Tools" menu
4. Test each menu item:
   - Settings...
   - View Logs...
   - Clear Results

**Expected Results:**
- All menu items are clickable
- Appropriate dialogs open for each action
- No errors or crashes occur

### Test Case 3: Profile Management
**Objective:** Test configuration profile creation, loading, and management

**Steps:**
1. Click "File" → "Manage Profiles..."
2. Verify Profile Manager dialog opens
3. Test "Create New" button:
   - Enter profile name: "test-manual"
   - Enter description: "Manual testing profile"
   - Select "Public" type
   - Select "Current Configuration" source
   - Click "Create"
4. Test profile loading:
   - Select the created profile
   - Click "Load Profile"
5. Test profile duplication:
   - Select existing profile
   - Click "Duplicate"
   - Enter new name: "test-duplicate"
   - Click "Duplicate"
6. Test profile deletion:
   - Select "test-duplicate" profile
   - Click "Delete"
   - Confirm deletion

**Expected Results:**
- Profile Manager dialog displays existing profiles
- Profile creation succeeds with confirmation message
- Profile loading updates current configuration
- Profile duplication creates new profile with same settings
- Profile deletion removes profile with confirmation

### Test Case 4: Configuration Editing
**Objective:** Test configuration parameter editing through GUI

**Steps:**
1. Click "Tools" → "Settings..."
2. Navigate through all configuration tabs:
   - General Settings
   - Path Settings
   - Compression Settings
   - Performance Settings
3. Modify settings:
   - Change "Minimum File Size (GB)" to 2.0
   - Toggle "Enable Parallel Processing"
   - Change "Max Parallel Jobs" to 4
   - Add exclude path: "\\TestExclude\\"
4. Click "Apply" then "OK"
5. Reopen settings to verify changes persisted

**Expected Results:**
- Settings dialog opens with current configuration values
- All settings are editable
- Changes are saved and persist
- Configuration validation prevents invalid values

### Test Case 5: File Discovery
**Objective:** Test VHDX file discovery functionality

**Steps:**
1. In main window, click "Discovery" tab
2. Click "Add Path" button
3. Select a directory containing VHDX files (or test directory)
4. Click "Scan" button
5. Wait for scan completion
6. Review discovered files in the list

**Expected Results:**
- Path selection dialog opens
- Scan process shows progress indicator
- Discovered files appear in results table
- File details (size, in-use status) are displayed correctly

### Test Case 6: Compression Operations
**Objective:** Test file compression functionality

**Steps:**
1. Ensure files are discovered (Test Case 5)
2. Select one or more files from the list
3. Click "Dry Run" button first
4. Review dry run results
5. If satisfied, click "Compress Selected" button
6. Monitor progress indicator
7. Review compression results

**Expected Results:**
- Dry run shows what would be compressed without making changes
- Actual compression shows progress updates
- Results show before/after sizes and compression ratios
- No errors occur during compression

### Test Case 7: Logging and Error Handling
**Objective:** Test logging functionality and error handling

**Steps:**
1. Click "Logs" tab
2. Perform various operations to generate log entries
3. Test log filtering (if available)
4. Click "Tools" → "View Logs..." for external log viewer
5. Intentionally trigger an error (e.g., scan invalid path)
6. Verify error is logged and displayed appropriately

**Expected Results:**
- Log entries appear in real-time
- Different log levels are distinguishable
- Error messages are clear and helpful
- External log viewer shows complete log history

---

## Web-Based GUI Testing

### Test Case 8: Web Application Launch
**Objective:** Verify the web application launches and is accessible

**Steps:**
1. Run: `python -m gui.web_gui`
2. Note the URL displayed (typically http://127.0.0.1:8080)
3. Open web browser and navigate to the URL
4. Verify web interface loads completely

**Expected Results:**
- Web server starts without errors
- Browser automatically opens (if configured)
- Web interface loads with all elements visible
- WebSocket connection establishes (check browser console)

### Test Case 9: Web Interface Navigation
**Objective:** Test web interface tab navigation and responsiveness

**Steps:**
1. Click each tab in the web interface:
   - Discovered Files
   - Results
   - Statistics
   - Logs
   - Configuration
   - Profiles
2. Verify each tab loads content appropriately
3. Test browser refresh functionality
4. Test browser back/forward buttons

**Expected Results:**
- All tabs are accessible and functional
- Content loads correctly for each tab
- Interface remains responsive
- Browser navigation works correctly

### Test Case 10: Web Profile Management
**Objective:** Test profile management through web interface

**Steps:**
1. Click "Profiles" tab
2. Click "Create New" button
3. Fill in profile creation form:
   - Name: "web-test-profile"
   - Description: "Web interface test"
   - Type: Public
   - Source: Current Configuration
4. Click "Create" button
5. Test profile loading by clicking "Load" on existing profile
6. Test profile duplication
7. Test profile deletion

**Expected Results:**
- Profile creation modal opens correctly
- Form validation works (try invalid names)
- Profile creation succeeds with notification
- Profile list updates dynamically
- Load/duplicate/delete operations work correctly

### Test Case 11: Web Configuration Management
**Objective:** Test configuration editing through web interface

**Steps:**
1. Click "Configuration" tab
2. Modify various configuration settings:
   - General settings (file size, retries)
   - Compression settings (method, backup options)
   - Performance settings (parallel processing)
3. Click "Save Configuration" button
4. Click "Reload Configuration" to verify changes

**Expected Results:**
- Configuration form displays current settings
- Form fields are properly validated
- Changes are saved successfully
- Reload shows updated configuration

### Test Case 12: Web Real-time Updates
**Objective:** Test WebSocket real-time updates during operations

**Steps:**
1. Open browser developer tools (F12)
2. Go to "Network" or "Console" tab
3. Initiate a file scan or compression operation
4. Monitor WebSocket messages in developer tools
5. Verify progress updates appear in real-time in the UI

**Expected Results:**
- WebSocket connection is established
- Progress messages are received and displayed
- UI updates reflect operation status
- No WebSocket connection errors

### Test Case 13: Web API Testing
**Objective:** Test REST API endpoints directly (advanced)

**Steps:**
1. Use browser developer tools or curl/Postman
2. Test API endpoints:
   - GET /api/config
   - PUT /api/config
   - GET /api/profiles
   - POST /api/profiles/create
   - POST /api/scan
3. Verify appropriate responses and status codes

**Expected Results:**
- API endpoints return correct status codes
- Response data is properly formatted (JSON)
- Error responses include helpful error messages
- Authentication/authorization works if implemented

---

## Cross-Platform Testing

### Test Case 14: Windows-Specific Features
**Objective:** Test Windows-specific functionality

**Steps:**
1. Test Hyper-V integration (if available)
2. Test Windows path handling (backslashes, drive letters)
3. Test Windows service integration
4. Test Windows-specific VHDX file detection

**Expected Results:**
- Windows paths are handled correctly
- Hyper-V VMs are detected if available
- No path-related errors occur

### Test Case 15: Linux Compatibility
**Objective:** Test application functionality on Linux

**Steps:**
1. Run application on Linux system
2. Test file path handling (forward slashes)
3. Test permission handling
4. Verify GUI appearance and functionality

**Expected Results:**
- Application runs without Windows-specific errors
- File paths are handled correctly
- GUI appears correctly on Linux
- All features work as expected

---

## Theme and Accessibility Testing

### Test Case 16: Theme Support
**Objective:** Test light/dark theme functionality

**Steps:**
1. Test with system default theme
2. Test manual theme switching (if implemented)
3. Verify theme consistency across all UI elements
4. Test theme persistence across application restarts

**Expected Results:**
- Themes are applied correctly
- All UI elements respect theme settings
- Text remains readable in all themes
- Theme changes are persistent

### Test Case 17: Accessibility Testing
**Objective:** Test application accessibility features

**Steps:**
1. Test keyboard navigation through all UI elements
2. Test screen reader compatibility (if possible)
3. Test high contrast mode compatibility
4. Test with different font sizes

**Expected Results:**
- All UI elements are keyboard accessible
- Tab order is logical
- High contrast modes work correctly
- Application is usable with different font sizes

---

## Performance Testing

### Test Case 18: Large File Set Testing
**Objective:** Test performance with large numbers of files

**Steps:**
1. Test discovery with directories containing many files (100+)
2. Monitor memory usage during operations
3. Test responsiveness during long-running operations
4. Verify progress updates remain accurate

**Expected Results:**
- Application remains responsive with large file sets
- Memory usage remains reasonable
- Progress indicators are accurate
- No timeouts or crashes occur

### Test Case 19: Concurrent Operations
**Objective:** Test multiple simultaneous operations

**Steps:**
1. Attempt to start multiple scans simultaneously
2. Test GUI responsiveness during operations
3. Verify proper operation queuing/blocking
4. Test cancellation functionality

**Expected Results:**
- Concurrent operations are handled gracefully
- UI provides appropriate feedback
- Operations don't interfere with each other
- Cancellation works correctly

---

## Error Scenario Testing

### Test Case 20: Network/File Access Errors
**Objective:** Test error handling for common failure scenarios

**Steps:**
1. Test with inaccessible network paths
2. Test with locked/in-use VHDX files
3. Test with insufficient permissions
4. Test with corrupted configuration files

**Expected Results:**
- Clear error messages are displayed
- Application doesn't crash
- Recovery options are provided where possible
- Logs contain helpful diagnostic information

---

## Final Verification

### Test Case 21: End-to-End Workflow
**Objective:** Test complete workflow from start to finish

**Steps:**
1. Launch application (desktop or web)
2. Configure settings
3. Create custom profile
4. Discover VHDX files
5. Perform dry run
6. Execute compression
7. Review results
8. Export results
9. Save configuration

**Expected Results:**
- Complete workflow executes without errors
- All data is preserved correctly
- Results are accurate and meaningful
- Export functionality works correctly

---

## Test Report Template

### Test Execution Summary
- **Date:** [Date of testing]
- **Tester:** [Tester name]
- **Environment:** [Windows/Linux version, Python version]
- **Application Version:** [Git commit/version]

### Test Results
- **Total Tests:** 21
- **Passed:** [Number]
- **Failed:** [Number]
- **Skipped:** [Number]

### Failed Tests
- [List failed test cases with brief description of issues]

### Issues Found
- [Description of any bugs or issues discovered]

### Recommendations
- [Suggestions for improvements or fixes]

---

## Notes for Testers

1. **Safety First:** Always backup important VHDX files before testing compression operations
2. **Test Data:** Use test/development VHDX files when possible
3. **Logging:** Enable verbose logging to capture detailed information during testing
4. **Browser Testing:** Test web interface on multiple browsers (Chrome, Firefox, Edge)
5. **Documentation:** Document any unexpected behavior or usability issues
6. **Performance:** Note any performance issues or areas for improvement

This manual testing guide should be executed regularly during development and before each release to ensure the quality and reliability of both GUI interfaces.