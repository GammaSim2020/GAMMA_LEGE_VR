import logging
import ConfigParser

def setup_logging():
    # Full logging goes to 'GAMMA.log'
    logging.basicConfig(level=logging.DEBUG,
                        format='%(asctime)s %(levelname)s %(message)s',
                        filename='GAMMA.log',
                        filemode='w')
    l = logging.getLogger()
    # Important log messeges go to the console as well
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter('%(levelname)-6s %(message)s'))
    l.addHandler(console)

# Import system modules
import sys
sys.path.append("lib")  # Off-line option
import os

# Import libraries
import distutils.dir_util
import shutil
import Tkinter as tk
from PIL import Image, ImageTk

# Import program modules
try:
    import ConfMgr
except:
    logging.exception("Error loading program modules")
    sys.exit(1)

def check_dir():
    scr_dir_1 = r"\\nacl0400\INTERREGIONAL\GAMMA\08 GAMMA PRODUCCION\GAMMA"
    scr_dir_2 = r"\\nacl0400.nav.es\INTERREGIONAL\GAMMA\08 GAMMA PRODUCCION\GAMMA"
    if os.path.isdir(scr_dir_1):
        scr_dir = scr_dir_1
    else:
        scr_dir = scr_dir_2
    return scr_dir

def versions():
    print("Directorio de origen (PRODUCCION):"), scr_dir
    print("Directorio local GAMMA:"), dst_dir
    crrVer = int(crr_ver.replace('.', ''))
    newVer = int(new_ver.replace('.', ''))
    print("Searching for updates...")
    print("System GammaSim version:"), new_ver
    print("Current GammaSim version:"), crr_ver
    return crrVer, newVer

def verify(crrVer, newVer):
    if newVer != crrVer:
        print("New version exists:"), new_ver
        print("Updating..."), new_ver
        flag = True
    else:
        print("System updated")
        flag = False
    return flag

conf = ConfMgr.GammaConfig()
newconf = ConfMgr.GammaConfNew()
scr_dir = check_dir()
dst_dir = "C:/GAMMA"
crr_ver = conf.ver
new_ver = newconf.ver
flag = False

crrVer, newVer = versions()
flag = verify(crrVer, newVer)

# New start Update window
root = tk.Tk()
x_window = 800
y_window = 400
x_screen = (root.winfo_screenwidth() / 2) - (x_window / 2)
y_screen = (root.winfo_screenheight() / 2) - (y_window / 2)
poswindow = str(x_window) + "x" + str(y_window) + "+" + str(x_screen) + "+" + str(y_screen)
root.geometry(poswindow)
root.overrideredirect(True)

image11 = Image.open("C:/GAMMA/img/background_sup_1.png")
image12 = Image.open("C:/GAMMA/img/background_sup_2.png")
image13 = Image.open("C:/GAMMA/img/background_sup_3.png")
image21 = Image.open("C:/GAMMA/img/background_med_1.png")
image22_1 = Image.open("C:/GAMMA/img/background_med_2.png")    # Searching for updates
image22_2 = Image.open("C:/GAMMA/img/background_med_2_2.png")  # No updates available
image22_3 = Image.open("C:/GAMMA/img/background_med_2_3.png")  # System updated
image22_4 = Image.open("C:/GAMMA/img/background_med_2_4.png")  # Starting GAMMA
image22_5 = Image.open("C:/GAMMA/img/background_med_2_5.png")  # System update available
image22_6 = Image.open("C:/GAMMA/img/background_med_2_6.png")  # Updating. Please, wait
image23 = Image.open("C:/GAMMA/img/background_med_3.png")
image31 = Image.open("C:/GAMMA/img/background_bajo_1.png")
image32 = Image.open("C:/GAMMA/img/background_bajo_2.png")
image33 = Image.open("C:/GAMMA/img/background_bajo_3.png")
fondo11 = ImageTk.PhotoImage(image11)
fondo12 = ImageTk.PhotoImage(image12)
fondo13 = ImageTk.PhotoImage(image13)
fondo21 = ImageTk.PhotoImage(image21)
fondo221 = ImageTk.PhotoImage(image22_1)
fondo222 = ImageTk.PhotoImage(image22_2)
fondo223 = ImageTk.PhotoImage(image22_3)
fondo224 = ImageTk.PhotoImage(image22_4)
fondo225 = ImageTk.PhotoImage(image22_5)
fondo226 = ImageTk.PhotoImage(image22_6)
fondo23 = ImageTk.PhotoImage(image23)
fondo31 = ImageTk.PhotoImage(image31)
fondo32 = ImageTk.PhotoImage(image32)
fondo33 = ImageTk.PhotoImage(image33)
bk11 = tk.Label(root, image=fondo11, borderwidth=0).place(x=0, y=0)
bk12 = tk.Label(root, image=fondo12, borderwidth=0).place(x=150, y=0)
bk13 = tk.Label(root, image=fondo13, borderwidth=0).place(x=650, y=0)
bk21 = tk.Label(root, image=fondo21, borderwidth=0).place(x=0, y=300)
# bk22 = tk.Label(root, image=fondo221, borderwidth=0).place(x=150, y=300)  # variable
bk23 = tk.Label(root, image=fondo23, borderwidth=0).place(x=650, y=300)
bk31 = tk.Label(root, image=fondo31, borderwidth=0).place(x=0, y=329)
bk32 = tk.Label(root, image=fondo32, borderwidth=0).place(x=150, y=329)
bk33 = tk.Label(root, image=fondo33, borderwidth=0).place(x=650, y=329)

# Images list selection, update and start GAMMA.py
global yes_list, not_list, count
yes_list = [fondo221, fondo225, fondo226, fondo224]
not_list = [fondo221, fondo223, fondo224]
count = 0

def img_not():
    global count
    if count < 3:
        tk.Label(root, image=not_list[count], borderwidth=0).place(x=150, y=300)
        count += 1
        root.after(3000, img_not)
    else:
        root.destroy()
        os.system('GAMMA.py')

def img_yes():
    global count
    if count < 4:
        tk.Label(root, image=yes_list[count], borderwidth=0).place(x=150, y=300)
        count += 1
        if count == 3:
            root.after(3000, img_yes)
            update()  # Starts copy and replace source dir to destination dir
            print("System updated")
        else:
            root.after(3000, img_yes)
    else:
        root.destroy()
        os.system('GAMMA.py')

def update():
    exclude_files = ["GAMMA.ini", "Thumbs.db"]
    try:
        if not os.path.exists(scr_dir):
            logging.error("Source directory does not exist: {}".format(scr_dir))
            return

        if not os.path.exists(dst_dir):
            os.makedirs(dst_dir)

        total_files = 0
        for root, dirs, files in os.walk(scr_dir):
            for file in files:
                if file not in exclude_files:
                    total_files += 1

        if total_files == 0:
            logging.warning("No files to copy in the source directory.")
            return

        copied_files = 0

        for root, dirs, files in os.walk(scr_dir):
            relative_path = os.path.relpath(root, scr_dir)
            dest_path = os.path.join(dst_dir, relative_path)

            if not os.path.exists(dest_path):
                os.makedirs(dest_path)

            for file in files:
                if file not in exclude_files:
                    src_file = os.path.join(root, file)
                    dst_file = os.path.join(dest_path, file)

                    try:
                        shutil.copy2(src_file, dst_file)
                        copied_files += 1

                        progress = (copied_files / float(total_files)) * 100
                        # print "Progress: {:.2f}% - Copied: {}".format(progress, src_file)
                        sys.stdout.write("\rProgress: {:.2f}% - Copied: {}".format(progress, src_file))
                        sys.stdout.flush()
                        logging.info("Copied: {}".format(src_file))
                    except OSError as e:
                        logging.warning("Error copying {}: {}".format(src_file, e))
                else:
                    logging.info("Excluded: {}".format(file))

        # logging.info("Directory successfully copied from {} to {}, excluding {}".format(
        #     scr_dir, dst_dir, exclude_files))
        print("\nDirectory successfully copied from {} to {}, excluding {}".format(
            scr_dir, dst_dir, exclude_files))
        print "Progress: 100% - Copy completed."
    except Exception as e:
        logging.error("General error while copying the directory: {}".format(e))

    gamma_ini_path = r"C:\GAMMA\GAMMA.ini"
    update_ini_parameter(gamma_ini_path, "Global", "ver", newVer)

def update_ini_parameter(file_path, section, parameter, value):
    value = str(value)
    new_ver = value[0] + '.' + value[1] + '.' + value[2:]
    try:
        config = ConfigParser.ConfigParser()
        config.read(file_path)

        # Check if the "Settings" section exists
        if not config.has_section(section):
            config.add_section(section)

        # Update the "ver" parameter
        config.set(section, "ver", new_ver)

        # Write the changes back to the file
        with open(file_path, "w") as config_file:
            config.write(config_file)

        print "Updated version to {}".format(new_ver)
    except IOError as e:
        print "Error updating {}: {}".format(file_path, e)

def main():
    if flag:
        img_yes()
    else:
        img_not()

main()
root.mainloop()
