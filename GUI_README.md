# AutoFarmers GUI

A beautiful graphical user interface for the AutoFarmers project that provides easy access to all farming scripts for 7DS Grand Cross.

## Features

- **Tabbed Interface**: Each farmer has its own tab with dedicated controls and images
- **Real-time Terminal Output**: See live output from running farmers as they work
- **Easy Configuration**: Simple forms for each farmer's settings - no need to remember command lines
- **Global and Japanese Clients**: Choose the game version from the top bar and keep the same farmer workflows
- **Process Management**: Start and stop farmers with dedicated buttons
- **Farmer Images**: Visual representation of each farming type
- **Window Resizing**: Automatically resizes your game window for optimal performance
- **Open-source Core**: The AutoFarmers core is free and open source; optional compiled extensions may have separate terms

## How to Use

### Starting the GUI

1. **Open PowerShell as Administrator**: Right-click on the Start menu and select "Windows PowerShell (Admin)"
2. **Navigate to the scripts folder**: Copy the path to your AutoFarmers folder and add `\scripts` to the end
3. **Run the GUI**: Type `python AutoFarmers.py` and press Enter

### Using the Interface

1. **Select a Game Version**: Choose **Global (English)** or **Japan (Japanese)** from the top bar
2. **Select a Farmer**: Click on the tab for the farmer you want to use (Bird, Deer, Dogs, etc.)
3. **Configure Settings**: Fill in the required settings in the left panel:
   - **Password**: Your account password (optional, for auto-login)
   - **Clears**: Number of runs or "inf" for infinite farming
   - **Difficulty**: For applicable farmers (Demon, Final Boss)
   - **Demons to Farm**: For Demon Farmer, select which demons to battle
   - **Time to Sleep**: How long to wait between actions (in seconds)
   - **Do Dailies**: Check this box to complete daily missions automatically
   - **Whale mode**: For Floor 4 Deer/Dogs and Snake farmers — enables the high-gear strategy (image and requirements update dynamically)
4. **Start Farming**: Click the green "START" button
5. **Monitor Progress**: Watch the real-time output in the terminal window on the right
6. **Stop Farming**: Click the red "STOP" button when done

### DevTools

Open **🛠 DevTools** between **Settings** and **About** to use the development tools. Pause or stop all Farmers first. Each tool resizes the selected game window before capturing it.

- **Test screenshot**: enter a vision name without `vio.` (for example, `startbutton`) and a threshold from 0 to 1. Suggestions include public names and names from installed private Farmer builds that support DevTools. You can also type any name; the terminal explains if it cannot be found. The image marks separate match locations.
- **Determine coordinates**: view the full screenshot and its dimensions, then click it to print coordinates in the DevTools terminal. You can save this full screenshot afterward.
- **Capture hand** and **Show card types**: choose 3 or 4 units. Cards appear together, with numbered results in the terminal from left to right.
- **Crop picker**: drag over an area, then press Enter to preview the crop and read its coordinates. Escape cancels selection.

Close the image window or press Escape to finish. Farmer Start, Resume, and Resize are unavailable while a tool is open. **Stop** in DevTools ends a tool; paused Farmers stay paused.

To keep an image, close its window, enter a **Save folder** and **Filename**, then click **Save image**. Browse can choose the folder. The folder is remembered across GUI restarts; the filename is kept only for this session. Images save as PNG, and replacing an existing file asks for confirmation. Nothing saves permanently until you click **Save image**.

Tools can also run directly from the repository root, for example:

```powershell
python scripts/development.py screenshot-test --vision startbutton --threshold 0.70
python scripts/development.py capture-hand --units 3
python scripts/development.py crop
```

### Available Farmers

- **Demon Farmer**: Battle OG, Bell, Red, Gray, and Crimson demons
- **Bird Farmer**: Farm Hraesvelgr floors 1-3 for bird materials
- **Bird Floor 4**: Farm Hraesvelgr floor 4 (hardest bird content)
- **Deer Farmer**: Farm Eikthyrnir floors 1-3 for deer materials
- **Deer Floor 4**: Farm Eikthyrnir floor 4
- **Dogs Farmer**: Farm Skoll and Hati floors 1-3 for dog materials
- **Snake Farmer**: Farm Nidhogrr floors 1-3 for snake materials (whale mode available)
- **Final Boss**: Battle final bosses with different difficulty levels
- **Daily Quests Farmer**: Run standalone daily missions, with optional daily PVP

### Requirements

- **Python 3.12 (64-bit)**: Download from Microsoft Store (recommended) or python.org. AutoFarmers only supports Python 3.12.
- **All AutoFarmers Dependencies**: Run `python -m pip install -r requirements.txt` in the main `AutoFarmers/` folder

### Important Notes

- **Game Window**: The GUI automatically resizes your 7DS Grand Cross window to 538x921 pixels for optimal performance
- **Independent Farmers**: Each farmer runs separately, so you can stop one without affecting others
- **Remembered Game Version**: Global is the first-run default; afterward the GUI restores the last successful selection
- **Safe Version Switching**: The selector is locked while any farmer is running
- **Japanese Asset Fallback**: Japanese runs prefer `scripts/images/japan/` and use the corresponding Global image when a Japanese file is missing
- **Direct Script Launches**: Standalone farmer scripts use the `game_version` preference saved in `scripts/config/config.yaml`
- **Memory Efficient**: Output is limited to prevent memory issues during long farming sessions
- **Licensing**: The core is free and open source. Check the license included with each optional compiled extension.

### Troubleshooting

- **GUI won't start**: 
  - Make sure you're running from the `scripts\` directory
  - Ensure 64-bit Python 3.12 is installed
  - Try running PowerShell as Administrator
- **Farmer won't start**: 
  - Check that all dependencies are installed (`pip install -r requirements.txt`)
  - Make sure your game is running and visible
  - Verify the game window can be resized
  - Sometimes the farmer takes a bit to start, be patient
- **No output**: 
  - Some farmers take time to start up
  - Check that your game is in the correct state
  - Try clicking the "CLEAR" button and starting again
- **Can't stop farmer**: 
  - The GUI will force-stop after 5 seconds if needed
  - You can also close the GUI window to stop all farmers
- **Window resize issues**: 
  - Make sure your game window is not minimized
  - Try manually resizing your game window first
  - Click the "RESIZE" button to manually trigger window resizing

### Tips for Best Results

1. **Start with Simple Farmers**: Try Bird Farmer or Deer Farmer first to get familiar with the system
2. **Use Infinite Mode**: Set "Clears" to "inf" for continuous farming
3. **Enable Dailies**: Check "Do Dailies" to maximize your daily rewards
4. **Monitor Output**: Keep an eye on the terminal to see what's happening
5. **Test Settings**: Start with default settings and adjust as needed
6. **Keep Game Visible**: Don't minimize the game window while farming

Happy farming! 🎮 
