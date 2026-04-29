# Smart File Organizer

A Python GUI application that organizes files in a selected folder using Tkinter.

## Features

- Organize files by category, extension, date, or smart keyword-based matching
- Preview the organization plan in a searchable tree
- Include subfolders recursively
- Scan for duplicate files by hash
- Customize category rules and file extensions
- Create project folder templates and apply them to new folders
- Backup organized files to a designated location
- Watch a folder and auto-organize on a schedule
- Analytics dashboard with category breakdown and size summary
- Drag-and-drop folder selection when available
- Undo the last organization operation
- Export the application log to a text file
- Avoid duplicate file names by renaming collisions

## Requirements

- Python 3.9+
- Tkinter (usually included with Python on Windows)

Optional:

- `tkinterdnd2` for improved drag-and-drop support

## Installation

Install optional drag-and-drop support if needed:

```bash
pip install tkinterdnd2
```

## Usage

1. Open a command prompt in the project folder.
2. Run:

```bash
python organizer.py
```

3. Select the folder you want to organize.
4. Optionally drag a folder onto the folder entry field if your environment supports it.
5. Choose an organization mode.
6. Enable `Include subfolders (recursive)` if you want to sort files from nested directories.
7. Click `Preview` to inspect planned moves.
8. Click `Organize Now` to apply changes.
9. Use `Undo Last` to reverse the previous organization session in the same folder.
10. Use `Export Log` to save the operation log to a text file.

## Custom category rules

Click `Edit categories...` to add or update categories and file extensions.
Rules are saved automatically to a local file in your home directory:

- `~/.smart_file_organizer_categories.json`

## Notes

- The app creates destination subfolders automatically.
- Undo history is stored in the selected folder as `.smart_file_organizer_history.json`.
- If drag-and-drop is unavailable, use the Browse button to choose the folder.
