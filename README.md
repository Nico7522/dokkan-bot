# Dokkan Bot
![ddmugb2-b79a8d4f-76ba-4005-8e20-4650b661b134](https://github.com/user-attachments/assets/5f0395c8-05c8-44b0-b617-561ac1bd2d50)

This program connects to an Android device using ADB (Android Debug Bridge), captures screenshots, and processes these images using OpenCV. It includes functionalities for image matching and type/depth/resolution consistency checks.

## Requirements

- Python 3.x
- OpenCV
- NumPy
- adbutils
- ADB (Android Debug Bridge)

## Installation

1. Install Python from the [official website](https://www.python.org/).
2. Install ADB on your system. Follow the instructions [here](https://developer.android.com/studio/command-line/adb) to set it up.
3. Clone this repository and navigate to the project directory:
    ```bash
    git clone https://github.com/akaya0/dokkan-bot.git
    cd dokkan-bot
    ```
4. Install the required Python libraries using pip:
    ```bash
    pip install opencv-python-headless numpy adbutils
    ```

## Easy mode (Windows, no command line)

1. Install [Python](https://www.python.org/downloads/) and tick **"Add python.exe to PATH"** during the installation.
2. Download this repository (green **Code** button > **Download ZIP**) and extract it.
3. Start your emulator (or plug in your phone with USB debugging enabled) and open Dokkan.
4. Double-click **`start_gui.bat`**. The first launch installs what is needed, which takes a minute.
5. Choose your device, the difficulty and the number of clears, then click **Start**.

ADB is included, so you do not need to install it separately.

On macOS/Linux, or if you already installed the requirements: `python gui.py`

## Usage

1. Ensure your Android device is connected to your computer with USB debugging enabled.
2. Choose the level to farm
3. Run the script:
    ```bash
    python main.py
    ```

### Options

| Option | Default | Description |
| --- | --- | --- |
| `-d`, `--difficulty` | `3` | Level to farm: 0 EZA, 1 Hard, 2 Z-Hard, 3 Super, 4 Super2, 5 Super3 |
| `-s`, `--successes` | unlimited | Stop after this many cleared levels |
| `-t`, `--threshold` | `0.81` | Minimum match score (0 to 1). Raise it if the bot taps the wrong things, lower it if templates are not recognized |
| `-c`, `--config` | `actions_config.json` | Path to the actions config file |

Example: `python main.py -d 2 -s 50 -t 0.85`

## Troubleshooting

- **Device not found**: Ensure that your device is connected and USB debugging is enabled. Run `adb devices` to check if your device is listed. And check for other adb instances.
- **Templates not recognized**: Even though there are error checks your device might need their own templates, replace accordingly. (and post an issue for it so I can check it out)
- **Virtual Environment**: I strongly advice using conda/venv, because i got no clue what im actually doing. 🫡❤️

## To-Do

- **Tournament**: I think the most important one is to add a tournament support, I mean at a normal rate there's no way to beat it otherwise?!

## Notes

 I'm pretty new to image recognition and such, and this script seems really slow (for just matching grayscales yk). This is most likley because this is using mainly the CPU? I'm currently reading through the opencv docs and I think there are ways to use a dedicated GPU to handle the image processing. So we will see-- 

## Disclaimer

This software is provided "as is", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose, and noninfringement. In no event shall the authors be liable for any claim, damages, or other liability, whether in an action of contract, tort, or otherwise, arising from, out of, or in connection with the software or the use or other dealings in the software. **Use this script at your own risk.**

## License

This project is licensed under the MIT License.

## Acknowledgments

- [OpenCV](https://opencv.org/)
- [NumPy](https://numpy.org/)
- [adbutils](https://github.com/yt-dlp/yt-dlp)
- [ADB](https://developer.android.com/studio/command-line/adb)
