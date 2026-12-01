#Import the tkinter package to create the GUI and Initialize the GUIfrom tkinter import  *
import tkinter
from tkinter import *
from tkinter import filedialog, ttk
from tkinter import messagebox
from tkinter import ttk

#Import Package to allow for the finding of files
import os
import re

#Initialize the GUI
root = Tk()
import sys
import updater
from version import __version__
root.title('DLS GUI ' + __version__)
#Windows: lets the installer of an update wait for the GUI to close
_running_mutex = updater.Hold_Running_Mutex()
#root.configure(bg='white')
root.geometry("1050x725")#(x,y)


#Import Maplotlib to plot data
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter, LogLocator, MaxNLocator, FuncFormatter
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import (FigureCanvasTkAgg,NavigationToolbar2Tk)
from matplotlib.backend_tools import Cursors


#Import numpy and math to help with the math
import numpy as np
import math

#Imports for Packages for the Analysis Algorthuims (This is done in the main file to help in the freezing process to generate the executible)
from scipy.optimize import curve_fit
from scipy import optimize

#For timing of events
import time

#Import the Analysis Algorthuims
import DLS_linear_fit
import DLS_quad_fit
import DLS_cubic_fit
import DLS_quartic_fit
import DLS_contin
import DLS_REPES
import DLS_DYNALS
import DLS_NNLS

#Initialize the tau column and g2 column of the data
global tau
global g2
global TimeChange
tau = []
g2 = []
TimeChange = False
filename = ""
#Reference lines (tau low, tau high, beta) drawn on the G2 plot
guide_lines = []
#True only after Run() completed successfully, used by the export functions
results_ready = False
last_method = ""
#Normalization of the last analysis (see Normalize_Check)
data_normal = 0
#Results of the analyses shown in the plots (one per Run, emptied by Clear), used by Export Fit Parameters
fit_runs = []

#Name proposed when a plot is saved as an image: data file name plus the name of the plot
def Image_Name(name):
    base = os.path.splitext(os.path.basename(filename))[0] if filename else 'DLS'
    return (base + '_' + name + '.png').replace(' ', '_')

#Matplotlib toolbar of a plot: reset view, back/forward, pan, zoom, subplot spacing, save as image (png, pdf, svg, ...)
#The toolbar is not packed: the caller places it under the plot
def Add_Toolbar(canvas, window, name):
    toolbar = NavigationToolbar2Tk(canvas, window, pack_toolbar=False)
    canvas.get_default_filename = lambda: Image_Name(name)
    toolbar.update()
    return toolbar

#Show every error raised inside a GUI callback in a message box (the GUI is often launched with pythonw, without console)
import traceback
def Show_Callback_Error(exc, val, tb):
    traceback.print_exception(exc, val, tb)
    messagebox.showerror("DLS GUI - Error", str(exc.__name__) + ": " + str(val))
root.report_callback_exception = Show_Callback_Error

#Compute the baseline as the mean of g2 between tau_low and tau_high
def Compute_Baseline(tauLC, g2LC, tau_low, tau_high):
    tauLC = np.asarray(tauLC)
    g2LC = np.asarray(g2LC)
    if len(tauLC) == 0:
        raise ValueError("No data loaded. Load a data file first.")
    if tau_low > tau_high:
        tau_low, tau_high = tau_high, tau_low
    mask = (tauLC > tau_low) & (tauLC < tau_high)
    if not np.any(mask):
        raise ValueError("No data points between Low tau and High tau: change the baseline range.")
    return float(np.mean(g2LC[mask]))

#Default baseline range: from the 22nd last point to the 2nd last point
def Default_Baseline_Range(tauLC):
    length = len(tauLC)
    if length < 3:
        raise ValueError("The data file must contain at least 3 points.")
    return tauLC[max(0, length - 22)], tauLC[length - 2]

#Random initial guess (1D, reproducible) for the regularization algorithms
def Initial_Guess(n):
    x0_in = np.ones(n) + (10 ** (-3)) * np.random.default_rng(0).random(n)
    return np.divide(x0_in, np.sum(x0_in))

#Methods that need a size distribution range
REG_METHODS = ("DYNALS", "Contin", "NNLS", "REPES")
CUMULANT_METHODS = ("Linear Fit", "Quad Fit", "Cubic Fit", "Quartic Fit")

def Check_Method():
    if select_methods.get() not in REG_METHODS + CUMULANT_METHODS:
        raise ValueError("Choose a fitting algorithm first.")

#Convert the cumulant fit parameters (Gamma, k2, k3, k4) into mean, standard deviation, skewness and excess kurtosis of the decay-rate distribution
#The models use (k2*t)^2, (k3*t)^3 and (k4*t)^4 so the central moments are mu2 = k2^2, mu3 = k3^3, mu4 = k4^4
def Cumulant_Moments(Fit_Param):
    mean = Fit_Param[0]
    sigma = Fit_Param[1] if len(Fit_Param) > 1 else 0.0
    skew = (Fit_Param[2] / sigma) ** 3 if (len(Fit_Param) > 2 and sigma > 0) else 0.0
    kurt = (Fit_Param[3] / sigma) ** 4 - 3 if (len(Fit_Param) > 3 and sigma > 0) else 0.0
    return mean, sigma, skew, kurt

#Function that checks if it is normalized and if it is not it normalizes the data

#Cumulant fit of the given order (1 = linear, 2 = quad, 3 = cubic, 4 = quartic).
#Each fit starts from the result of the previous order. k2 must not start close to 0: the models depend on k2^2,
#so the gradient vanishes there and the fit would stay stuck at k2 ~ 0 (monodisperse result)
def Cumulant_Fit(order, tauLC, g2NormLC, B, beta):
    Fit_data, Fit_Param = DLS_linear_fit.DLS_linear_fit(tauLC, g2NormLC, B, beta)
    Gamma = Fit_Param[0]
    if order >= 2:
        Fit_Param, Fit_data = DLS_quad_fit.DLS_quad_fit(tauLC, g2NormLC, B, beta, [Gamma, 0.3 * Gamma])
    if order >= 3:
        Fit_Param, Fit_data = DLS_cubic_fit.DLS_cubic_fit(tauLC, g2NormLC, B, beta, [Fit_Param[0], Fit_Param[1], 0.1 * Gamma])
    if order >= 4:
        Fit_Param, Fit_data = DLS_quartic_fit.DLS_quartic_fit(tauLC, g2NormLC, B, beta, [Fit_Param[0], Fit_Param[1], Fit_Param[2], 0.3 * Gamma])
    return Fit_Param, Fit_data

#Data types. "g2": G2 data with a baseline different from zero (raw counts or normalized g2 = 1 + beta*g1^2).
#"g2-1" and "g1\u00b2": data already normalized with the baseline at zero (g2-1 = beta*g1^2, or g1^2)
DTYPE_G2 = "g2"
DTYPE_G2M1 = "g2-1"
DTYPE_G1SQ = "g1\u00b2"

#Normalize the data so that g2Norm = beta*g1^2 with the baseline at zero.
#Normalized = 0: the data had a baseline B != 0 and were divided by it (fit back to data units: Fit*B + B)
#Normalized = 1: the data already had the baseline at zero, only the offset B is removed (fit back to data units: Fit + B)
def Normalize_Check(tauLC,g2LC,B,beta):
    g2LC = np.asarray(g2LC, dtype=float)
    if (select_dtype.get() in (DTYPE_G2M1, DTYPE_G1SQ)):
        #Baseline at zero: just remove the residual offset of the baseline
        g2Norm = np.subtract(g2LC, B)
        beta = beta - B
        Normalized = 1
    else:
        #G2 data: C(tau) = G2(tau)/B - 1 (valid both for raw counts and for g2 normalized to 1)
        if (abs(B) < 0.1):
            raise ValueError("The baseline of the data is about zero: the data seem to be g2-1 or g1\u00b2. Select the matching Data Type.")
        g2Norm = np.subtract(np.divide(g2LC,B),1)
        beta = beta/B-1
        Normalized = 0
    if (beta <= 0):
        raise ValueError("Beta must be larger than the baseline: check the Choose Beta value.")
    g1_squared = np.divide(g2Norm, beta)
    return g2Norm , Normalized,beta,g1_squared

#Bring the fit (normalized, baseline at zero) back to the units of the data
def Denormalize(Fit_data, B, normal):
    if (normal == 0):
        return np.add(np.multiply(Fit_data, B), B)
    return np.add(Fit_data, B)

#Value of beta in the units of the data
def Beta_Data_Units(beta, B, normal):
    return B*beta+B if normal == 0 else beta+B

#Normalized error of the fit. For G2 data it is relative to the data, for data with the baseline at zero
#(where the data go to zero) it is relative to the amplitude beta
def Normalized_Error(data, Fit_data, B, beta, normal):
    residual = np.subtract(data, Fit_data)
    if (normal == 0):
        with np.errstate(divide='ignore', invalid='ignore'):
            return np.divide(residual, data)
    return np.divide(residual, beta)

#Default beta: mean of the first two points (the user can change it in Choose Beta)
def Default_Beta(g2LC):
    return float(0.5*(g2LC[0]+g2LC[1]))

#Gram-Charlier expansion of the normal distribution with given mean, variance, skewness and excess kurtosis
#(same formula as statsmodels.sandbox.distributions.extras.pdf_mvsk, implemented here to avoid the statsmodels/pandas dependency)
def Gram_Charlier_pdf(mean, variance, skew, kurt):
    sig = np.sqrt(variance)
    def pdffunc(x):
        z = (np.asarray(x) - mean) / sig
        he3 = z**3 - 3*z
        he4 = z**4 - 6*z**2 + 3
        return (1 + skew/6.0*he3 + kurt/24.0*he4) * np.exp(-z*z/2.0) / np.sqrt(2*np.pi) / sig
    return pdffunc

#Generate a modified boltzman distibution based on the coefficiients provided based of a Gram-Charlier expansion on a Gaussian distribution found on github
def Distrubution(mean,sigma,skew,kurt,min,max):
    #This is done to ensure that the average is always included break the dist into two halfs meeting at the mean
    points = int(Entry_points.get())
    half = int(points/2)

    #If Log Scale is desired
    if(select_dist_type.get() == 'Logarithmic'):
        x0L = np.logspace(np.log10(max), np.log10(mean), half)
        x0R = np.logspace(np.log10(mean), np.log10(min), half)
        Plot_prob.set_xscale('log')
    #If Linear Scale is desired
    else:
        x0L = np.linspace(max,mean,half)
        x0R = np.linspace(mean,min,half)
        Plot_prob.set_xscale('linear')
    #Decreasing decay rate (increasing radius) also when the mean is outside the size range set by the user
    x0 = np.sort(np.concatenate((x0L,x0R)))[::-1]

    #Get the distribution data and normalize it to sum up to 1
    #pdf_mvsk expects [mean, variance, skewness, excess kurtosis]
    pdf = Gram_Charlier_pdf(mean,sigma**2,skew,kurt)
    y0 = np.abs(pdf(x0))
    y0 = np.divide(y0,np.sum((y0)))
    return x0 , y0

#Conversion factor from the time unit of the data files to seconds
TIME_FACTORS = {'s': 1, 'ms': 1e-3, 'µs': 1e-6}
def Time_Factor():
    return TIME_FACTORS[select_time_type.get()]

#Load data and get the plots G2 plot up and running
def LoadData():
    #Initialize global varibles
    global filename,Figure_g2, count_update,tau,g2,beta,Plot_g2,TimeChange,results_ready
    #Check If Switching Time: reload the same file with the new time unit
    if(TimeChange):
        TimeChange = False
        new_filename = filename
    else:#Ask user for the file
        root.filename = filedialog.askopenfilename(initialdir= "/" , title = "Select A File",filetypes=(("txt files","*.txt"),("all files","*.*")))
        new_filename = root.filename
    #Nothing to load (dialog cancelled or no file loaded yet): keep the current data
    if(not new_filename):
        return

    #Read the file before clearing anything so that a bad file does not destroy the current data
    file_data = np.loadtxt(new_filename,usecols=(0,1),ndmin=2)
    if(len(file_data) < 3):
        raise ValueError("The data file must contain at least 3 points.")
    filename = new_filename

    #Consider the case already a plot: remove all the current information on the plots
    if(count_update > 0):
        count_update = 0
        Clear()
        Entry_low.delete(0,'end')
        Entry_beta.delete(0,'end')
        Entry_high.delete(0,'end')
    results_ready = False
    fit_runs.clear()
    #The images of the plots are saved by default in the folder of the data file
    matplotlib.rcParams['savefig.directory'] = os.path.dirname(filename)
    for line in list(Plot_g2.lines):
        line.remove()
    guide_lines.clear()
    if Plot_g2.get_legend() is not None:
        Plot_g2.get_legend().remove()

    filenameshort = os.path.basename(filename)
    button_data.configure(text=filenameshort)

    TimeFactor = Time_Factor()

    #Import the data into the global vectors preallocated
    tau = file_data[:,0]*TimeFactor
    g2 = file_data[:,1]
    #Find some default taus for the baseline calculation ,betas
    tau_low, tau_high = Default_Baseline_Range(tau)
    Entry_low.insert(0,str(float('%.3g' %tau_low)))
    Entry_high.insert(0,str(float('%.3g' %tau_high)))
    beta = Default_Beta(g2)
    Entry_beta.insert(0,str("{:.3e}".format(beta)))
    #With the imported data input the data into G2 graph using red open circles
    label = 'Data'
    Plot_G2(tau,g2,'ro',label)
    Update()

#Read the physical parameters of the main window (SI units: wavelength in m, viscosity in Pa s, temperature in K)
def Read_Physical_Parameters():
    global wavelength, refractive, viscosity, temperature, boltzman_con
    wavelength = float(Entry_wavelength.get()) * 10 ** (-9)
    refractive = float(Entry_refractive.get())
    viscosity = float(Entry_viscosity.get())
    temperature = float(Entry_temperant.get()) + 273.15
    boltzman_con = 1.38064852 * 10 ** (-23)

#Scattering vector q (1/m) for a scattering angle in degrees
def Scattering_Vector(angle):
    return (4 * np.pi * refractive / wavelength) * np.sin(np.deg2rad(angle / 2))

#Hydrodynamic radius (nm) from the decay rate of g1 (1/s): D = Gamma/q^2, R = kT/(6 pi eta D)
def Radius_From_Gamma(Gamma, q):
    return boltzman_con * temperature / (6 * np.pi * viscosity * (Gamma / q ** 2)) * 10 ** 9

#Decay rates of g1 (1/s) corresponding to the radii r_dist (nm) at the scattering vector q
def Gamma_From_Radius(r_dist, q):
    return boltzman_con * temperature * q ** 2 / (6 * np.pi * viscosity * np.multiply(r_dist, 10 ** (-9)))

#Size range set by the user in the main window (None if it is not set or not valid)
def User_Size_Range():
    try:
        user_min, user_max = float(Entry_min.get()), float(Entry_max.get())
    except ValueError:
        return None
    if (0 < user_min < user_max):
        return user_min, user_max
    return None

#Scattering angle written in the file name (e.g. "Run1_26deg.txt", "sample_90.5gradi.txt"), "" if not found
ANGLE_IN_NAME = re.compile(r'(\d+(?:[.,]\d+)?)\s*(?:deg|gradi|°)', re.IGNORECASE)
def Angle_From_Name(name):
    match = ANGLE_IN_NAME.search(name)
    return match.group(1).replace(',', '.') if match else ""

#First channels of the correlator that are not valid (e.g. -1, 0 or negative values, written by some correlators
#before the first real lag time): they are removed from the start of a data set of the Multi-Angle analysis
def Trim_Invalid_Start(tauLC, g2LC):
    tauLC, g2LC = np.asarray(tauLC, dtype=float), np.asarray(g2LC, dtype=float)
    valid = np.flatnonzero(g2LC > 0)
    first = int(valid[0]) if len(valid) else len(g2LC)
    if (len(g2LC) - first < 3):
        raise ValueError("less than 3 valid points (all the values are zero or negative)")
    return tauLC[first:], g2LC[first:], first

#Default beta of the Multi-Angle analysis: median of the first 5 points, so that a single noisy first channel does
#not change it (the mean of the first two points is used for a single file, where beta can be set by hand)
def Multi_Default_Beta(g2LC):
    return float(np.median(np.asarray(g2LC, dtype=float)[:5]))

#Files written by this GUI: never loaded as data
EXPORT_SUFFIXES = ("_FitData.txt", "_FitParam.txt", "_L_Curve.txt", "_MultiAngle.txt")

#Read the data sets of a file. First column: tau. Two columns: one data set (g2). More columns: one data set per
#column, each for a different angle. Lines that are not numeric (header) are skipped; when the header has one
#number for each g2 column (e.g. "tau 30 60 90" or "time 30deg 60deg 90deg") they are used as angles.
#Returns a list of (name, file path used for the exports, tau, g2, angle text)
def Read_Data_Sets(path):
    rows = []
    header = None
    with open(path, 'r', errors='replace') as fp:
        for line in fp:
            tokens = re.split(r'[\s;]+', line.strip())
            tokens = [t for t in tokens if t != ""]
            if (not tokens):
                continue
            try:
                rows.append([float(t) for t in tokens])
            except ValueError:
                if (not rows):
                    header = tokens
    if (not rows):
        raise ValueError("no numeric data")
    n_cols = len(rows[0])
    if (n_cols < 2 or any(len(r) != n_cols for r in rows)):
        raise ValueError("the rows must all have the same number of columns (at least 2)")
    data = np.array(rows)
    Default_Baseline_Range(data[:, 0])
    name = os.path.basename(path)
    if (n_cols == 2):
        tau_c, g2_c, n_cut = Trim_Invalid_Start(data[:, 0], data[:, 1])
        return [(name, path, tau_c, g2_c, Angle_From_Name(name), n_cut)]
    #Angles from the header: one number for each g2 column
    angles = [""] * (n_cols - 1)
    if (header is not None):
        numbers = [re.search(r'\d+(?:[.,]\d+)?', t) for t in header]
        numbers = [m.group(0).replace(',', '.') for m in numbers if m]
        if (len(numbers) == n_cols - 1):
            angles = numbers
        elif (len(numbers) == n_cols):
            angles = numbers[1:]
    root_name, ext = os.path.splitext(path)
    sets = []
    for col in range(1, n_cols):
        set_name = name + " [col " + str(col + 1) + "]"
        try:
            tau_c, g2_c, n_cut = Trim_Invalid_Start(data[:, 0], data[:, col])
        except ValueError as error:
            raise ValueError(set_name + ": " + str(error))
        sets.append((set_name, root_name + "_col" + str(col + 1) + ext, tau_c, g2_c, angles[col - 1], n_cut))
    return sets

#Multi-Angle analysis. Each data set is analysed on its own (same method and settings of the main window, the
#scattering angle of each set), then the mean decay rates of all the angles are combined in a Gamma vs q^2 fit
def MultiAngle():
    AngleWindow = Toplevel(root)
    AngleWindow.title('DLS GUI Multi Angle')
    AngleWindow.geometry("640x320")
    #One entry per data set: file path used for the exports, raw tau (file units), g2 and the Entry with the angle
    Multi_Sets = []
    #File for the results of the combined analysis
    Multi_Folder = [""]

    #Buttons
    Frame_Buttons = Frame(AngleWindow)
    Frame_Buttons.pack(fill='x')
    Button(Frame_Buttons, text="Load Folder", command=lambda: LoadMulti()).pack(side='left', padx=5, pady=5)
    Button(Frame_Buttons, text="Load Multi-Column File", command=lambda: LoadMultiFile()).pack(side='left', padx=5, pady=5)
    Button(Frame_Buttons, text="Run Multi", command=lambda: RunMulti()).pack(side='right', padx=5, pady=5)
    #Combined analysis of the angles (Gamma vs q^2 fit) at the end of Run Multi
    Combined_Analysis = BooleanVar(AngleWindow, value=True)
    Checkbutton(Frame_Buttons, text="Γ vs q² fit", variable=Combined_Analysis).pack(side='right', padx=5, pady=5)
    #Number of first points ignored in every data set (after the invalid ones, <= 0, removed automatically)
    Entry_Skip = Entry(Frame_Buttons, width=4)
    Entry_Skip.insert(0, "0")
    Entry_Skip.pack(side='right', pady=5)
    Label(Frame_Buttons, text="Skip first points:").pack(side='right', padx=(5, 0), pady=5)
    Label(AngleWindow, text="Files: 1st column tau, then one g2 column per angle. Angles in the file names (e.g. 26deg) "
          "or in the header of a multi-column file are filled in automatically", fg='gray30', wraplength=620,
          justify='left').pack(anchor='w', padx=5)

    #Scrollable list of the data sets
    Frame_List = Frame(AngleWindow)
    Frame_List.pack(fill='both', expand=True)
    Canvas_List = Canvas(Frame_List, highlightthickness=0)
    Scroll_List = Scrollbar(Frame_List, orient='vertical', command=Canvas_List.yview)
    Canvas_List.configure(yscrollcommand=Scroll_List.set)
    Scroll_List.pack(side='right', fill='y')
    Canvas_List.pack(side='left', fill='both', expand=True)
    Frame_Rows = Frame(Canvas_List)
    Canvas_List.create_window((0, 0), window=Frame_Rows, anchor='nw')
    Frame_Rows.bind('<Configure>', lambda e: Canvas_List.configure(scrollregion=Canvas_List.bbox('all')))
    AngleWindow.bind('<MouseWheel>', lambda e: Canvas_List.yview_scroll(int(-e.delta / 120), 'units'))

    #Load all the data files of a folder (each file can have one or more g2 columns)
    def LoadMulti():
        path = filedialog.askdirectory(parent=AngleWindow)
        if(not path):
            return
        #Only data files: skip hidden files and the files exported by this GUI
        candidates = sorted(os.path.join(path, f) for f in os.listdir(path)
                            if os.path.isfile(os.path.join(path, f)) and not f.startswith('.') and not f.endswith(EXPORT_SUFFIXES))
        Fill_Sets(candidates, os.path.join(path, "Results_MultiAngle.txt"))

    #Load a single file with the tau column and one g2 column for each angle
    def LoadMultiFile():
        path = filedialog.askopenfilename(parent=AngleWindow, title="Select A File",
                                          filetypes=(("txt files", "*.txt"), ("all files", "*.*")))
        if(not path):
            return
        Fill_Sets([path], os.path.splitext(path)[0] + "_MultiAngle.txt")

    def Fill_Sets(files, results_name):
        #Read everything first: a load that finds nothing does not remove the current data sets
        sets = []
        skipped = []
        for path in files:
            try:
                sets.extend(Read_Data_Sets(path))
            except Exception as exc:
                skipped.append(os.path.basename(path) + " (" + str(exc) + ")")
        if(skipped):
            messagebox.showwarning("Multi Angle", "These files were skipped because they are not valid data files:\n" + "\n".join(skipped), parent=AngleWindow)
        if(not sets):
            messagebox.showerror("Multi Angle", "No valid data found.", parent=AngleWindow)
            return

        #Remove the rows of a previous load
        for widget in Frame_Rows.winfo_children():
            widget.destroy()
        Multi_Sets.clear()
        Multi_Folder[0] = results_name

        TimeFactor = Time_Factor()
        Label(Frame_Rows, text="Data set", anchor='w').grid(row=0, column=0, sticky='w', padx=5)
        Label(Frame_Rows, text="Angle (" + u"\N{DEGREE SIGN}" + ")").grid(row=0, column=1, padx=5)
        Label(Frame_Rows, text="Invalid first points removed").grid(row=0, column=2, padx=5)
        for name, export_path, tau_raw, g2_raw, angle_text, n_cut in sets:
            row = len(Multi_Sets) + 1
            Label(Frame_Rows, text=str(n_cut)).grid(row=row, column=2, padx=5)
            Entry_FileName = Entry(Frame_Rows, width=45)
            Entry_FileName.insert(0, name)
            Entry_FileName.config(state='readonly')
            Entry_FileName.grid(row=row, column=0, padx=5, pady=1, sticky='w')
            Entry_Angle = Entry(Frame_Rows, width=10)
            Entry_Angle.insert(0, angle_text)
            Entry_Angle.grid(row=row, column=1, padx=5, pady=1)
            Multi_Sets.append({'file': export_path, 'name': name,
                               'tau_raw': tau_raw, 'g2': g2_raw, 'angle_entry': Entry_Angle})
            color = 'C' + str((row - 1) % 10) + 'o'
            Plot_G2(tau_raw * TimeFactor, g2_raw, color, name)

    def RunMulti():
        global tau, g2, error, r_dist, x, Fit_data, Fit_Param, gamma_prob, beta, B
        global filename, results_ready, last_method, data_normal
        Check_Method()
        if(not Multi_Sets):
            raise ValueError("Load the data sets first.")
        angles = []
        for data_set in Multi_Sets:
            text = data_set['angle_entry'].get().strip().replace(',', '.')
            if(text == ""):
                raise ValueError("Insert the scattering angle of every data set (" + data_set['name'] + ").")
            angle = float(text)
            if(not 0 < angle < 180):
                raise ValueError("The scattering angle must be between 0 and 180 degrees (" + data_set['name'] + ").")
            angles.append(angle)
        try:
            n_skip = int(Entry_Skip.get().strip() or "0")
        except ValueError:
            raise ValueError("Skip first points must be an integer number (0 to use all the points).")
        if (n_skip < 0):
            raise ValueError("Skip first points cannot be negative.")
        for data_set in Multi_Sets:
            if (len(data_set['g2']) - n_skip < 10):
                raise ValueError("Skip first points is too large: less than 10 points left in " + data_set['name'] + ".")
        Read_Physical_Parameters()
        if (Entry_regularization.get() == ""):
            Entry_regularization.insert(0, '0.5')
        method = select_methods.get()
        PlotRange = 100 if select_dist_type.get() == 'Logarithmic' else 10
        TimeFactor = Time_Factor()

        #First pass: baseline, beta and normalization (same defaults used when a single file is loaded) and
        #mean decay rate from the 2nd order cumulant fit (z-average, used for the size range and the Gamma vs q^2 fit)
        prepared = []
        for data_set, angle in zip(Multi_Sets, angles):
            tau_s = data_set['tau_raw'][n_skip:] * TimeFactor
            g2_s = data_set['g2'][n_skip:]
            tau_low, tau_high = Default_Baseline_Range(tau_s)
            B_s = Compute_Baseline(tau_s, g2_s, tau_low, tau_high)
            try:
                g2Norm_s, normal_s, beta_s, g1_squared_s = Normalize_Check(tau_s, g2_s, B_s, Multi_Default_Beta(g2_s))
            except ValueError as exc:
                #Noisy first channels of the correlator can still give a wrong beta
                raise ValueError(data_set['name'] + " (angle " + str(angle) + "): " + str(exc) + "\nIn Multi-Angle beta "
                                 "is the median of the first 5 points used: increase Skip first points if the first "
                                 "channels are noisy.")
            q_s = Scattering_Vector(angle)
            Param2, _ = Cumulant_Fit(2, tau_s, g2Norm_s, B_s, beta_s)
            prepared.append({'set': data_set, 'angle': angle, 'q': q_s, 'tau': tau_s, 'g2': g2_s, 'B': B_s,
                             'beta': beta_s, 'normal': normal_s, 'g2Norm': g2Norm_s, 'g1_squared': g1_squared_s,
                             'Gamma': Param2[0], 'r_mean': Radius_From_Gamma(Param2[0], q_s)})

        #Size range: the one of the main window if set, otherwise automatic. The regularization methods use the same
        #radius grid for every angle, wide enough for all the data sets
        user_range = User_Size_Range()
        if (method in REG_METHODS):
            if (user_range is not None):
                r_min, r_max = user_range
            else:
                r_min = min(p['r_mean'] for p in prepared) / PlotRange
                r_max = max(p['r_mean'] for p in prepared) * PlotRange
            n_pts = int(Entry_points.get())
            if (select_dist_type.get() == 'Logarithmic'):
                r_grid = np.logspace(np.log10(r_min), np.log10(r_max), n_pts)
            else:
                r_grid = np.linspace(r_min, r_max, n_pts)

        #Keep the data of the main window: the loop below overwrites the global variables used by the export
        main_tau, main_g2, main_filename = tau, g2, filename
        main_beta, main_B, main_normal = globals().get('beta'), globals().get('B'), data_normal
        try:
          for index, p in enumerate(prepared):
            color = 'C' + str(index % 10)
            label = str(float('%.4g' % p['angle'])) + u"\N{DEGREE SIGN}"
            tau_s, g2Norm_s, B_s, beta_s = p['tau'], p['g2Norm'], p['B'], p['beta']
            if (method in REG_METHODS):
                r_dist = r_grid
                gamma = Gamma_From_Radius(r_dist, p['q'])
                #Same initial guess of a single Run: the result does not depend on the order of the files
                x0 = Initial_Guess(n_pts)
            if (method in CUMULANT_METHODS):
                Fit_Param, Fit_data = Cumulant_Fit(CUMULANT_METHODS.index(method) + 1, tau_s, g2Norm_s, B_s, beta_s)
            elif (method == 'Contin' or method == "NNLS"):
                W = np.diag(np.ones(len(p['g1_squared'])))
                if (method == "NNLS"):
                    Fit_data, gamma, x = DLS_NNLS.DLS_NNLS(tau_s, p['g1_squared'], gamma, 0, W, x0)
                else:
                    Fit_data, gamma, x = DLS_contin.DLS_contin(tau_s, p['g1_squared'], gamma, float(Entry_regularization.get()), W, x0)
                Fit_data = Fit_data * beta_s
                x = x / np.sum(x)
            elif (method == "REPES"):
                g1 = np.sqrt(np.clip(p['g1_squared'], 0, None))
                a0 = np.ones(n_pts) / n_pts
                Fit_data, gamma, x = DLS_REPES.DLS_REPES(tau_s, g1, np.divide(1, gamma), float(Entry_regularization.get()), a0)
                Fit_data = np.multiply(np.square(Fit_data), beta_s)
            elif (method == "DYNALS"):
                g1 = np.sqrt(np.clip(p['g1_squared'], 0, None))
                Fit_data, gamma, x = DLS_DYNALS.DLS_DYNALS(tau_s, g1, gamma, x0)
                Fit_data = beta_s * (Fit_data ** 2)

            #Size distribution
            if (method == "Linear Fit"):
                #The linear fit gives only the mean decay rate, no size distribution
                r_dist = np.array([])
                gamma_prob = np.array([])
                x = gamma_prob
            elif (method in CUMULANT_METHODS):
                #Same rule of a single Run: range of the main window if set, otherwise around the mean radius of this set
                if (user_range is not None):
                    r_min_s, r_max_s = user_range
                else:
                    r_min_s, r_max_s = p['r_mean'] / PlotRange, p['r_mean'] * PlotRange
                #The largest radius corresponds to the smallest decay rate
                Gamma_min, Gamma_max = Gamma_From_Radius(np.array([r_max_s, r_min_s]), p['q'])
                mean, sigma, skew, kurt = Cumulant_Moments(Fit_Param)
                gamma_dist, gamma_prob = Distrubution(mean, sigma, skew, kurt, Gamma_min, Gamma_max)
                r_dist = Radius_From_Gamma(gamma_dist, p['q'])
                x = gamma_prob
                Plot_Prob(r_dist, gamma_prob, color, label)
            else:
                Plot_Prob(r_dist, x, color, label)
                gamma_prob = x

            #Fit and error in the units of the data
            Fit_data = Denormalize(Fit_data, B_s, p['normal'])
            Plot_G2(tau_s, Fit_data, color, label)
            error = Normalized_Error(p['g2'], Fit_data, B_s, beta_s, p['normal'])
            Plot_Error(tau_s, error, color, label)

            #Export the fit data of this data set
            filename = p['set']['file']
            tau, g2, beta, B, data_normal = tau_s, p['g2'], beta_s, B_s, p['normal']
            last_method = method
            MultiExport()
        finally:
            #Restore the data of the main window. The results of the multi angle analysis are already exported
            tau, g2, filename = main_tau, main_g2, main_filename
            beta, B, data_normal = main_beta, main_B, main_normal
            results_ready = False

        if (Combined_Analysis.get()):
            Multi_Combined(prepared, Multi_Folder[0])


#Combined analysis of the angles: linear fit Gamma = D q^2 + Gamma0 of the mean decay rates (2nd order cumulant).
#For diffusing particles Gamma0 ~ 0 and D gives the hydrodynamic radius. Results shown in a window and saved in the data folder
def Multi_Combined(prepared, out_name):
    angles = np.array([p['angle'] for p in prepared])
    q2 = np.array([p['q'] ** 2 for p in prepared])
    Gamma = np.array([p['Gamma'] for p in prepared])
    D_app = Gamma / q2
    R_app = np.array([p['r_mean'] for p in prepared])
    n_angles = len(np.unique(angles))

    fit = None
    if (n_angles >= 2):
        #q^2 (~1e14 1/m^2) is scaled to order 1: otherwise the matrix is so ill-conditioned that lstsq drops the intercept
        q2_scale = float(np.mean(q2))
        A = np.column_stack((q2 / q2_scale, np.ones(len(q2))))
        coef, _, _, _ = np.linalg.lstsq(A, Gamma, rcond=None)
        D, Gamma0 = coef[0] / q2_scale, coef[1]
        sigma_D = sigma_G0 = float('nan')
        if (len(q2) > 2):
            residual = Gamma - A.dot(coef)
            s2 = np.sum(residual ** 2) / (len(q2) - 2)
            cov = s2 * np.linalg.inv(A.T.dot(A))
            sigma_D, sigma_G0 = np.sqrt(np.diag(cov))
            sigma_D = sigma_D / q2_scale
        R_h = boltzman_con * temperature / (6 * np.pi * viscosity * D) * 10 ** 9
        sigma_R = abs(R_h * sigma_D / D)
        fit = (D, sigma_D, Gamma0, sigma_G0, R_h, sigma_R)

    def fmt(v):
        return "{:.4e}".format(v) if np.isfinite(v) else "n/a (at least 3 angles)"

    #Export
    with open(out_name, 'w') as fp:
        fp.write("Multi-Angle analysis - Method: " + last_method + " - mean decay rate from the 2nd order cumulant fit\n\n")
        #Columns separated by spaces (fixed width). File: name of the exported files of the data set, without spaces
        names = [os.path.basename(p['set']['file']).replace(' ', '_') for p in prepared]
        width = max([len(n) for n in names] + [4]) + 2
        header = ["File", "Angle_(deg)", "q^2_(1/m^2)", "Gamma_(1/s)", "D_app_(m^2/s)", "R_app_(nm)"]
        fp.write(" " + header[0].ljust(width) + "".join(h.ljust(14) for h in header[1:]).rstrip() + "\n")
        for index, p in enumerate(prepared):
            cells = [str(p['angle']), fmt(q2[index]), fmt(Gamma[index]), fmt(D_app[index]), fmt(R_app[index])]
            fp.write(" " + names[index].ljust(width) + "".join(c.ljust(14) for c in cells).rstrip() + "\n")
        fp.write("\n")
        if (fit is None):
            fp.write("Gamma vs q^2 fit: at least two different angles are needed\n")
        else:
            fp.write("Gamma vs q^2 fit: Gamma = D q^2 + Gamma0\n")
            fp.write("D (m^2/s): " + fmt(fit[0]) + " +/- " + fmt(fit[1]) + "\n")
            fp.write("Gamma0 (1/s): " + fmt(fit[2]) + " +/- " + fmt(fit[3]) + "\n")
            fp.write("R_h (nm): " + fmt(fit[4]) + " +/- " + fmt(fit[5]) + "\n")

    #Window with the Gamma vs q^2 plot
    Top = Toplevel()
    Top.title("DLS GUI Multi Angle - Gamma vs q²")
    Top.geometry("620x520")
    if (fit is None):
        text = "At least two different angles are needed for the Gamma vs q² fit."
    else:
        def pm(v, form):
            return " ± " + form.format(v) if np.isfinite(v) else ""
        text = ("D = " + "{:.3e}".format(fit[0]) + pm(fit[1], "{:.2e}") + " m²/s     "
                + "R_h = " + "{:.4g}".format(fit[4]) + pm(fit[5], "{:.2g}") + " nm\n"
                + "Γ₀ = " + "{:.3e}".format(fit[2]) + pm(fit[3], "{:.2e}") + " 1/s (≈ 0 for diffusion)"
                + ("" if np.isfinite(fit[1]) else "\nThe uncertainties need at least 3 angles"))
    Label(Top, text=text + "\nSaved in: " + out_name, justify='left').pack(anchor='w', padx=5, pady=5)
    Figure_M = Figure(figsize=(6, 4))
    ax_M = Figure_M.subplots()
    q2_um = q2 * 10 ** (-12)
    ax_M.plot(q2_um, Gamma, 'bo', fillstyle='none', label='Data (2nd order cumulant)')
    for index in range(len(q2)):
        ax_M.annotate(str(float('%.4g' % angles[index])) + u"\N{DEGREE SIGN}", (q2_um[index], Gamma[index]),
                      textcoords='offset points', xytext=(5, 5), fontsize=8)
    if (fit is not None):
        q2_line = np.linspace(0, max(q2) * 1.05, 50)
        ax_M.plot(q2_line * 10 ** (-12), fit[0] * q2_line + fit[2], 'r-', label='Fit Γ = D q² + Γ₀')
    ax_M.set_xlim(left=0)
    ax_M.set_ylim(bottom=min(0, np.min(Gamma)))
    ax_M.set_xlabel("q² (µm⁻²)")
    ax_M.set_ylabel("Γ (1/s)")
    ax_M.ticklabel_format(style='sci', axis='y', scilimits=(0, 0))
    ax_M.legend(loc='upper left', frameon=True)
    Figure_M.tight_layout()
    canvas_M = FigureCanvasTkAgg(Figure_M, Top)
    Add_Toolbar(canvas_M, Top, 'Gamma_vs_q2').pack(side=BOTTOM, fill='x')
    canvas_M.get_tk_widget().pack(fill='both', expand=True)
    canvas_M.draw()


#Function to close the window for L-curve
def on_closing():
    #if messagebox.askokcancel("Quit", "Do you want to quit?"):
   root.quit()
root.protocol("WM_DELETE_WINDOW", on_closing)

#Smoothness of a size distribution: norm of its second differences. It is the quantity penalized (times alpha^2)
#by CONTIN and REPES, so it is the solution (semi)norm of the L-curve
def Smoothness_Norm(x):
    return float(np.linalg.norm(np.diff(np.asarray(x, dtype=float), n=2)))

#Corner of the L-curve: point of maximum curvature of (log residual norm, log smoothness norm) as a function of
#log alpha (Hansen). Returns the index of the corner (None if it cannot be found), the curvature and the number of
#points that are not on the L-curve (not monotone)
def L_Curve_Corner(alpha, residual, seminorm):
    alpha = np.asarray(alpha, dtype=float)
    curvature = np.full(len(alpha), np.nan)
    with np.errstate(divide='ignore', invalid='ignore'):
        rho = np.log10(np.asarray(residual, dtype=float))
        eta = np.log10(np.asarray(seminorm, dtype=float))
    valid = np.isfinite(rho) & np.isfinite(eta)
    n_finite = int(np.sum(valid))
    #Keep only the points of the L-curve itself: a point is discarded when another one has both a smaller (or equal)
    #residual and a smaller (or equal) smoothness norm (it happens e.g. with REPES at large alpha)
    for i in np.where(valid)[0]:
        others = valid.copy()
        others[i] = False
        if np.any(others & (rho <= rho[i]) & (eta <= eta[i]) & ((rho < rho[i]) | (eta < eta[i]))):
            valid[i] = False
    n_off = n_finite - int(np.sum(valid))
    if (np.sum(valid) < 4):
        return None, curvature, n_off
    t = np.log10(alpha[valid])
    rho, eta = rho[valid], eta[valid]
    if (np.ptp(rho) == 0 or np.ptp(eta) == 0):
        return None, curvature, n_off
    d_rho, d_eta = np.gradient(rho, t), np.gradient(eta, t)
    dd_rho, dd_eta = np.gradient(d_rho, t), np.gradient(d_eta, t)
    with np.errstate(divide='ignore', invalid='ignore'):
        kappa = (d_rho * dd_eta - dd_rho * d_eta) / (d_rho ** 2 + d_eta ** 2) ** 1.5
    #The finite differences at the two ends are not reliable. Where the curve hardly moves (alpha too small to change
    #the solution) the curvature is only numerical noise: those points are excluded
    speed = np.hypot(d_rho, d_eta)
    kappa[speed < 0.05 * np.max(speed)] = np.nan
    kappa[0] = kappa[-1] = np.nan
    curvature[valid] = kappa
    #The corner is the point of maximum positive curvature
    if (not np.any(curvature > 0)):
        return None, curvature, n_off
    return int(np.nanargmax(curvature)), curvature, n_off

#L-curve for the CONTIN and REPES methods: the analysis of the main window is repeated for 20 values of alpha
#(the same initial guess of Run, so each point is the result Run would give with that alpha)
def LCurve():
    method = select_methods.get()
    if (method not in ("Contin", "REPES")):
        raise ValueError("The L-Curve is available only for the Contin and REPES methods "
                         "(NNLS has no regularization and DYNALS does not use Alpha): select one of them.")
    if (len(tau) == 0):
        raise ValueError("No data loaded. Load a data file first.")
    result = messagebox.askquestion("L-Curve", "The L-Curve will take time, Do you still want to proceed")
    if (result != 'yes'):
        return
    Read_Physical_Parameters()
    global scattering, q
    scattering = float(Entry_scattering.get())
    q = Scattering_Vector(scattering)
    tau_high = float(Entry_high.get())
    tau_low = float(Entry_low.get())
    # Get baseline from low tau and high tau (local values: the results of the last Run are not changed)
    B_L = Compute_Baseline(tau, g2, tau_low, tau_high)
    g2Norm, normal, beta_L, g1_squared = Normalize_Check(tau, g2, B_L, float(Entry_beta.get()))

    #Size range: the one of the main window, or the same automatic range of Run (from the 2nd order cumulant fit)
    if (User_Size_Range() is None):
        Fit_Param2, _ = Cumulant_Fit(2, tau, g2Norm, B_L, beta_L)
        r_mean = Radius_From_Gamma(Fit_Param2[0], q)
        PlotRange = 10 if select_dist_type.get() == "Linear" else 100
        Entry_min.delete(0, END)
        Entry_min.insert(0, str(float('%.3g' % (r_mean / PlotRange))))
        Entry_max.delete(0, END)
        Entry_max.insert(0, str(float('%.3g' % (r_mean * PlotRange))))
    n_pts = int(Entry_points.get())
    r_min = float(Entry_min.get())
    r_max = float(Entry_max.get())
    if (select_dist_type.get() == 'Logarithmic'):
        r_dist_L = np.logspace(np.log10(r_min), np.log10(r_max), n_pts)
    else:
        r_dist_L = np.linspace(r_min, r_max, n_pts)
    gamma = Gamma_From_Radius(r_dist_L, q)
    W = np.diag(np.ones(len(g1_squared)))
    if (method == "REPES"):
        g1 = np.sqrt(np.clip(g1_squared, 0, None))
        MethodName = " for REPES"
    else:
        MethodName = " for CONTIN"

    # Values of alpha and norms
    #(below ~1e-3 the regularization term is negligible and the solution does not change; above 1e2 the
    #minimization becomes very slow and the fit is already far from the data)
    Npoints = 20
    alpha_dist = np.logspace(-4, 2, Npoints)
    res_norm = np.ones(Npoints)
    smooth_norm = np.ones(Npoints)
    for index in range(Npoints):
        if (method == "REPES"):
            a0 = np.ones(n_pts) / n_pts
            Fit_L, _, x_L = DLS_REPES.DLS_REPES(tau, g1, np.divide(1, gamma), alpha_dist[index], a0)
            Fit_L = np.square(Fit_L)
        else:
            Fit_L, _, x_L = DLS_contin.DLS_contin(tau, g1_squared, gamma, alpha_dist[index], W, Initial_Guess(n_pts))
        x_L = x_L / np.sum(x_L)
        res_norm[index] = np.linalg.norm(np.multiply(Fit_L, beta_L) - g2Norm)
        smooth_norm[index] = Smoothness_Norm(x_L)

    index_opt, curvature, n_off = L_Curve_Corner(alpha_dist, res_norm, smooth_norm)

    #Window with the L-curve
    Top = Toplevel()
    Top.title("DLS GUI L-Curve" + MethodName)
    Top.geometry("1000x515")
    if (index_opt is None):
        text = "The corner of the L-curve could not be found: choose Alpha from the plots."
    else:
        alpha_opt = float('%.3g' % alpha_dist[index_opt])
        Entry_regularization.delete(0, END)
        Entry_regularization.insert(0, str(alpha_opt))
        text = "Optimal Alpha (maximum curvature): " + str(alpha_opt) + "  -  copied in the Alpha field, press Run to use it"
    if (n_off > 0):
        text = text + "\nWarning: " + str(n_off) + " points are not on the L-curve (the solution is not monotone in alpha) and were ignored: check the plots"
    Label(Top, text=text).place(x=0, y=0, width=1000, height=45)

    #L-curve (log-log)
    Figure_L = Figure(figsize=(5, 4))
    ax_L = Figure_L.subplots()
    ax_L.loglog(res_norm, smooth_norm, 'bo-', fillstyle='none', markersize=5)
    if (index_opt is not None):
        ax_L.loglog(res_norm[index_opt], smooth_norm[index_opt], 'r*', markersize=12, label='α = ' + str(alpha_opt))
        ax_L.legend(loc='upper right', frameon=True)
    ax_L.set_title("L-Curve" + MethodName)
    ax_L.set_xlabel("Residual Norm")
    ax_L.set_ylabel("Smoothness Norm (2nd differences)")
    Figure_L.tight_layout()
    canvas_L = FigureCanvasTkAgg(Figure_L, Top)
    canvas_L.get_tk_widget().place(x=0, y=46, width=500, height=430)
    Add_Toolbar(canvas_L, Top, 'L_Curve').place(x=0, y=477, width=500, height=36)
    canvas_L.draw()

    #Norms and curvature vs alpha
    Figure_Res = Figure(figsize=(5, 4))
    ax1, ax3 = Figure_Res.subplots(2, 1, sharex=True)
    ax1.set_xscale('log')
    ax1.set_yscale('log')
    ax1.plot(alpha_dist, res_norm, 'ro', fillstyle='none', markersize=4)
    ax1.set_ylabel('Residual Norm', color='red')
    ax2 = ax1.twinx()
    ax2.set_yscale('log')
    ax2.plot(alpha_dist, smooth_norm, 'bo', fillstyle='none', markersize=4)
    ax2.set_ylabel('Smoothness Norm', color='blue')
    ax3.plot(alpha_dist, curvature, 'ko-', fillstyle='none', markersize=4)
    ax3.set_ylabel('Curvature')
    ax3.set_xlabel('Regularization Parameter α')
    if (index_opt is not None):
        for ax in (ax1, ax3):
            ax.axvline(alpha_dist[index_opt], color='g', linestyle='--')
    Figure_Res.tight_layout()
    canvas_Res = FigureCanvasTkAgg(Figure_Res, Top)
    canvas_Res.get_tk_widget().place(x=500, y=46, width=500, height=430)
    Add_Toolbar(canvas_Res, Top, 'L_Curve_Norms').place(x=500, y=477, width=500, height=36)
    canvas_Res.draw()

    # Export the L-curve values
    Export_L_Curve(alpha_dist, res_norm, smooth_norm, curvature, index_opt)

#When asked to run the system will save all the input data as a global variable

#When asked to run the system will save all the input data as a global variable
def Run():
    #Bring in the global variable
    global g2, tau, tau_high , tau_low,beta
    # Globalize the data for extraction
    global error
    global r_dist
    global x,gamma_prob
    global Fit_data, Fit_Param
    global B
    global results_ready, last_method, data_normal

    Check_Method()
    results_ready = False
    tau_high = float(Entry_high.get())
    tau_low = float(Entry_low.get())
    beta = float(Entry_beta.get())
    # Get baseline from low tau and high tau
    B = Compute_Baseline(tau, g2, tau_low, tau_high)

    #wavelength
    global wavelength
    wavelength = float(Entry_wavelength.get()) * 10**(-9)
    #refractive
    global refractive
    refractive = float(Entry_refractive.get())

    #Viscosity
    global viscosity
    viscosity = float(Entry_viscosity.get())

    #Temperant
    global temperature
    temperature = float(Entry_temperant.get()) + 273.15

    #Scattering
    global scattering
    scattering = float(Entry_scattering.get())

    #Boltzman Constant
    global boltzman_con
    boltzman_con = 1.38064852*10**(-23)

    #Get the scattering vectore q
    global q
    q = (4*np.pi*refractive/wavelength)*np.sin(np.deg2rad(scattering/2))

    #Check if the data is linearized
    g2Norm,normal,beta,g1_squared = Normalize_Check(tau,g2,B,beta)


    #Use the selected data method
    if(select_methods.get()=="Linear Fit"):
        Fit_data,Fit_Param = DLS_linear_fit.DLS_linear_fit(tau,g2Norm,B,beta)
        #Input Information to the GUI based on Model
        Entry_min.delete(0,'end')
        Entry_min.insert(0,'N/A')
        Entry_max.delete(0,'end')
        Entry_max.insert(0,'N/A')
    #Get the Size range (Min and Max)
    else:
        if(select_methods.get()=='Cubic Fit'):
            Fit_Param, Fit_data = Cumulant_Fit(3, tau, g2Norm, B, beta)
        elif(select_methods.get() == 'Quartic Fit'):
            Fit_Param, Fit_data = Cumulant_Fit(4, tau, g2Norm, B, beta)
        else:
            #Quad fit (also used to get the size range of the regularization methods)
            Fit_Param, Fit_data = Cumulant_Fit(2, tau, g2Norm, B, beta)
        #Get the diffusive coeff and average radius
        Diffusive_Coef = Fit_Param[0]/(np.square(q))
        r_mean = (boltzman_con*temperature)/(6*np.pi*viscosity*Diffusive_Coef)*10**9

       #Get the min and max range for the R-dist. Linear dist needs a smaller range because of the way the plot looks
        if(select_dist_type.get()=="Linear"):
            PlotRange = 10
        else:
            PlotRange = 100
        #If there is no value in min or max size to autofill a default value in. min is .01 times smaller and max is 100 times larger
        if(Entry_min.get()== '' or Entry_min.get()=='N/A'):
            #Consider if the dist type is linear or logarthimic
            Entry_min.delete(0,END)
            r_min = r_mean/PlotRange
            Entry_min.insert(0, str(float('%.3g' % r_min)))
        if(Entry_max.get()== ''or Entry_max.get()=='N/A'):
            Entry_max.delete(0,END)
            r_max = r_mean*PlotRange
            Entry_max.insert(0, str(float('%.3g' % r_max)))
        if(Entry_regularization.get()==''):
            Entry_regularization.insert(0,str('0.5'))

    #Get the distributions for the Method Selected (prob_plot: size distribution to plot, None for the linear fit)
    prob_plot = None
    if(select_methods.get()=="Linear Fit"):
        color = 'b'
        label = 'linear'
        #The linear fit gives only the mean decay rate, no size distribution
        r_dist = np.array([])
        gamma_prob = np.array([])
        x = gamma_prob
        #Input Information to the GUI based on Model
        Entry_min.delete(0,'end')
        Entry_min.insert(0,'N/A')
        Entry_max.delete(0,'end')
        Entry_max.insert(0,'N/A')
    #Use the distribution function to get the Cumulant Size Distributions
    elif(select_methods.get()=="Quad Fit" or select_methods.get()=="Cubic Fit" or select_methods.get()=='Quartic Fit'):
        r_min = float(Entry_min.get())
        r_max = float(Entry_max.get())
        # Get upper and lower bounds
        D_min = boltzman_con * temperature / (6 * np.pi * viscosity * r_min)
        Gamma_min = D_min * (q * q) * (10 ** 9)
        D_max = boltzman_con * temperature / (6 * np.pi * viscosity * r_max)
        Gamma_max = D_max * (q * q) * (10 ** 9)
        if(select_methods.get()=="Quad Fit"):
            color = 'g'
            label = 'Quad'
        elif(select_methods.get()=='Cubic Fit'):
            color = 'c'
            label = 'Cubic'
        elif(select_methods.get() == 'Quartic Fit'):
            color = 'm'
            label = 'Quartic'
        # Mean, standard deviation, skewness and kurtosis of the decay-rate distribution
        mean, sigma, skew, kurt = Cumulant_Moments(Fit_Param)
        gamma_dist, gamma_prob = Distrubution(mean, sigma, skew, kurt, Gamma_min, Gamma_max)
        x = gamma_prob
        D_dist = np.divide(gamma_dist,(q**2))*(10**-9)
        r_dist = np.divide(boltzman_con*temperature,np.multiply(6*np.pi*viscosity,D_dist))
        #If there is no value in min or max size to autofill a default value in. min is .01 times smaller and max is 100 times larger
        prob_plot = gamma_prob
    #If the Algorithuim desired is CONTIN or NNLS (alpha = 0)
    elif(select_methods.get()=="Contin" or select_methods.get()=="NNLS"):
        #g1_squared = np.divide(g2Norm,beta)
        reg_param = float(Entry_regularization.get())
        n_pts = int(Entry_points.get())
        r_min = float(Entry_min.get())
        r_max = float(Entry_max.get())
        if(select_dist_type.get() == 'Logarithmic'):
            r_dist = np.logspace(np.log10(r_min),np.log10(r_max),n_pts)
            Plot_prob.set_xscale('log')
        else:
            r_dist = np.linspace(r_min,r_max,n_pts)
        gamma = np.multiply(np.divide(1,r_dist),(16*boltzman_con*temperature*np.pi*(refractive**2)*((np.sin(np.deg2rad(scattering/2)))**2)/(6*viscosity*wavelength*wavelength))*(10**9))
        W =np.diag(np.ones(len(g1_squared)))
        #Initial Conditions
        x0 = Initial_Guess(len(gamma))
        #If NNLS
        if(select_methods.get()=="NNLS"):
            reg_param = 0
            color = 'k'
            label = 'NNLS'
            Fit_data, gamma, x = DLS_NNLS.DLS_NNLS(tau, g1_squared, gamma, reg_param, W, x0)
        else:
            color = 'y'
            label = 'Contin'
            Fit_data, gamma, x = DLS_contin.DLS_contin(tau, g1_squared, gamma, reg_param, W, x0)

        x = x/np.sum(x)
        Fit_data = np.multiply(Fit_data,beta)
        prob_plot = x
    #If REPES is sleceted
    elif(select_methods.get()=="REPES"):
        #g1_squared = np.divide(g2Norm,beta)
        g1_squared = [0 if i<0 else i for i in g1_squared]
        #REPES uses the kernel exp(-t/Tau), so it must fit g1 and not g1^2
        g1 = np.sqrt(g1_squared)
        reg_param = float(Entry_regularization.get())
        n_pts = int(Entry_points.get())
        r_min = float(Entry_min.get())
        r_max = float(Entry_max.get())
        if(select_dist_type.get() == 'Logarithmic'):
            r_dist = np.logspace(np.log10(r_min),np.log10(r_max),n_pts)
            Plot_prob.set_xscale('log')
        else:
            r_dist = np.linspace(r_min,r_max,n_pts)
        gamma = np.multiply(np.divide(1,r_dist),(16*boltzman_con*temperature*np.pi*(refractive**2)*((np.sin(np.deg2rad(scattering/2)))**2)/(6*viscosity*wavelength*wavelength))*10**9)
        Tau = np.divide(1,gamma)
        a0 = np.ones(len(Tau))
        a0 = np.divide(a0, np.sum(a0))
        Fit_data,gamma,x = DLS_REPES.DLS_REPES(tau,g1,Tau,reg_param,a0)
        Fit_data = np.multiply(np.square(Fit_data),beta)
        color = 'orangered'
        label = 'REPES'
        prob_plot = x
    #If DYNALS is sleceted
    elif(select_methods.get()=="DYNALS"):
        #g1_squared = np.divide(g2Norm,beta)
        g1_squared = [0 if i<0 else i for i in g1_squared]
        g1 = np.sqrt(g1_squared)
        n_pts = int(Entry_points.get())
        r_min = float(Entry_min.get())
        r_max = float(Entry_max.get())
        if(select_dist_type.get() == 'Logarithmic'):
            r_dist = np.logspace(np.log10(r_min),np.log10(r_max),n_pts)
            Plot_prob.set_xscale('log')
            dist = 0
        else:
            r_dist = np.linspace(r_min,r_max,n_pts)
            dist = 1
        gamma = np.multiply(np.divide(1,r_dist),(16*boltzman_con*temperature*np.pi*(refractive**2)*((np.sin(np.deg2rad(scattering/2)))**2)/(6*viscosity*wavelength*wavelength))*10**9)
        x0 = Initial_Guess(len(gamma))
        Fit_data,gamma,x = DLS_DYNALS.DLS_DYNALS (tau,g1,gamma,x0)
        Fit_data = np.multiply(np.square(Fit_data),beta)
        color = 'deepskyblue'
        label = 'DYNALS'
        prob_plot = x

    #A new fit on the same data gets a color not used by the fits already in the plots
    color, label = Run_Style(color, label)
    if (prob_plot is not None):
        Plot_Prob(r_dist, prob_plot, color, label)

    #Plot the Normal Data Based on the model.
    #Bring the fit back to the units of the data
    Fit_data = Denormalize(Fit_data, B, normal)
    data_normal = normal
    #Plot the fit onto the data
    Plot_G2(tau,Fit_data,color,label)

   #Plot the normal error
    error = Normalized_Error(g2, Fit_data, B, beta, normal)
    Plot_Error(tau,error,color,label)
    last_method = select_methods.get()
    results_ready = True
    #Keep the parameters of this analysis, so that Export Fit Parameters can export any of the fits shown in the plots
    run_label = str(len(fit_runs) + 1) + ". " + last_method
    if (last_method in ("Contin", "REPES")):
        run_label = run_label + ", Alpha " + Entry_regularization.get()
    if (last_method in REG_METHODS):
        run_label = run_label + ", " + Entry_min.get() + " - " + Entry_max.get() + " nm (parameters of the Quad Fit)"
    run = Current_Fit_Data()
    run.update({'label': run_label, 'Fit_Param': np.array(Fit_Param, dtype=float)})
    fit_runs.append(run)

#This function fills in the Min and Max size Entries if a regularization method is selected from the drop down menu
def Drop_Fun(Input):
    global g2, tau, tau_high, tau_low, beta
    #Nothing to compute until a data file is loaded
    if (len(tau) == 0):
        return
    if (select_methods.get() == "DYNALS" or select_methods.get() == "Contin" or select_methods.get() == "NNLS" or select_methods.get() == "REPES"):


        tau_high = float(Entry_high.get())
        tau_low = float(Entry_low.get())
        beta = float(Entry_beta.get())
        # Get baseline from low tau and high tau
        B = Compute_Baseline(tau, g2, tau_low, tau_high)

        # wavelength
        global wavelength
        wavelength = float(Entry_wavelength.get()) * 10 ** (-9)

        # refractive
        global refractive
        refractive = float(Entry_refractive.get())

        # Viscosity
        global viscosity
        viscosity = float(Entry_viscosity.get())

        # Temperant
        global temperature
        temperature = float(Entry_temperant.get()) + 273.15

        # Scattering
        global scattering
        scattering = float(Entry_scattering.get())

        # Boltzman Constant
        global boltzman_con
        boltzman_con = 1.38064852 * 10 ** (-23)

        global q
        q = (4 * np.pi * refractive / wavelength) * np.sin(np.deg2rad(scattering / 2))

        # Check if the data is linearized
        g2Norm, normal, beta,g1_squared = Normalize_Check(tau, g2, B, beta)
        # Initial guess
        Fit_Param, Fit_data = Cumulant_Fit(4, tau, g2Norm, B, beta)
         # Get the diffusive coeff and average radius
        Diffusive_Coef = Fit_Param[0] / (np.square(q))
        r_mean = (boltzman_con * temperature) / (6 * np.pi * viscosity * Diffusive_Coef) * 10 ** 9

        # Get the sigma of constant and find sigma of radius
        # If there is no value in min or max size to autofill a default value in. min is .01 times smaller and max is 100 times larger
        if (Entry_min.get() == '' or Entry_min.get() == 'N/A'):
            Entry_min.delete(0, END)
            r_min = r_mean / 100
            Entry_min.insert(0, str(float('%.3g' % r_min)))
        if (Entry_max.get() == '' or Entry_max.get() == 'N/A'):
            Entry_max.delete(0, END)
            r_max = r_mean * 100
            Entry_max.insert(0, str(float('%.3g' % r_max)))
        if (Entry_regularization.get() == ''):
            Entry_regularization.insert(0, str('0.5'))

#Clear only the graphs and eventually allow for the clearing of select graphs
def Clear():
    global results_ready
    results_ready = False
    fit_runs.clear()
    #Clear the Min and Max Peaks etc.
    Entry_min.delete(0,'end')
    Entry_max.delete(0,'end')

    #Clear the error and prob dist graphs (the first line is the empty place holder)
    for line in list(Plot_error.lines)[1:]:
        line.remove()
    if Plot_error.get_legend() is not None:
        Plot_error.get_legend().remove()
    for line in list(Plot_prob.lines)[1:]:
        line.remove()
    if Plot_prob.get_legend() is not None:
        Plot_prob.get_legend().remove()
    Plot_prob.relim()

    #Clear the G2 graph: keep only the data and the tau/beta reference lines
    for line in list(Plot_g2.lines)[1:]:
        if line not in guide_lines:
            line.remove()
    #Removes any writing in the legends
    if Plot_g2.get_legend() is not None:
        Plot_g2.get_legend().remove()
    if len(Plot_g2.lines) > 0:
        Plot_g2.legend(loc = 'lower left',frameon=True)
    canvas_Error.draw_idle()
    canvas_prob.draw_idle()
    canvas_g2.draw_idle()
    for toolbar in (toolbar_Error, toolbar_prob, toolbar_g2):
        toolbar.update()

#For the rounding up the linear plot area
def round_up(n, decimals=0):
    multiplier = 10 ** decimals
    return math.ceil(n * multiplier) / multiplier

#For roundind down down the linear plot area
def round_down(n, decimals=0):
    multiplier = 10 ** decimals
    return math.floor(n * multiplier) / multiplier

#Colors for the fits after the first one of each method (red is left to the data)
EXTRA_COLORS = ('tab:orange', 'tab:purple', 'tab:brown', 'tab:pink', 'tab:gray', 'tab:olive', 'tab:cyan', 'tab:blue',
                'tab:green', 'navy', 'darkgoldenrod', 'teal', 'indigo', 'lime', 'sienna', 'slategray')

#Color and legend label of a new fit: the color of the method if no fit in the plots uses it, otherwise a free color;
#if the same method is already in the plots the label gets the number of the fit (as in the Export lists)
def Run_Style(color, label):
    used = set()
    for line in list(Plot_g2.lines)[1:] + list(Plot_prob.lines)[1:] + list(Plot_error.lines)[1:]:
        if line not in guide_lines:
            used.add(matplotlib.colors.to_hex(line.get_color()))
    if (matplotlib.colors.to_hex(color) in used):
        free = [c for c in EXTRA_COLORS if matplotlib.colors.to_hex(c) not in used]
        color = free[0] if free else EXTRA_COLORS[len(fit_runs) % len(EXTRA_COLORS)]
    if any(run['method'] == select_methods.get() for run in fit_runs):
        label = label + " #" + str(len(fit_runs) + 1)
    return color, label

#Plot the R-dist. The x range is computed from all the distributions in the plot (the first line is the empty place
#holder): it covers the points above 0.1% of the peak of each distribution, with a margin, inside the radius grid
def Plot_Prob(xdata,ydata,color,labels):
    log_scale = (select_dist_type.get() == "Logarithmic")
    Plot_prob.set_xscale('log' if log_scale else 'linear')
    Plot_prob.plot(xdata, ydata, color =color,marker='o',label = labels,markersize = 3)
    Plot_prob.legend(loc = 'upper right',frameon=True)

    grid_min, grid_max, sig_min, sig_max = np.inf, -np.inf, np.inf, -np.inf
    for line in Plot_prob.lines[1:]:
        x_line = np.asarray(line.get_xdata(), dtype=float)
        y_line = np.asarray(line.get_ydata(), dtype=float)
        ok = np.isfinite(x_line) & np.isfinite(y_line)
        if (log_scale):
            ok &= x_line > 0
        if (not np.any(ok)):
            continue
        x_line, y_line = x_line[ok], y_line[ok]
        grid_min, grid_max = min(grid_min, x_line.min()), max(grid_max, x_line.max())
        peak = y_line.max()
        significant = x_line[y_line > 1e-3 * peak] if peak > 0 else x_line
        if (len(significant)):
            sig_min, sig_max = min(sig_min, significant.min()), max(sig_max, significant.max())
    if (not np.isfinite(grid_min) or grid_min == grid_max):
        canvas_prob.draw_idle()
        return
    if (not np.isfinite(sig_min)):
        sig_min, sig_max = grid_min, grid_max

    if (log_scale):
        #Margin of a quarter of decade on each side, at least half a decade shown
        lo, hi = np.log10(sig_min) - 0.25, np.log10(sig_max) + 0.25
        if (hi - lo < 0.5):
            mid = 0.5 * (lo + hi)
            lo, hi = mid - 0.25, mid + 0.25
        x_min, x_max = max(10 ** lo, grid_min), min(10 ** hi, grid_max)
    else:
        span = sig_max - sig_min
        if (span <= 0):
            span = 0.1 * (grid_max - grid_min)
        x_min, x_max = max(sig_min - 0.2 * span, grid_min), min(sig_max + 0.2 * span, grid_max)

    Plot_prob.set_xlim([x_min, x_max])
    #Automatic ticks with plain numbers (e.g. 0.5, 1, 10, 100) also below 1 nm
    if (log_scale):
        Plot_prob.xaxis.set_major_locator(LogLocator(base=10))
        Plot_prob.xaxis.set_minor_locator(LogLocator(base=10, subs=np.arange(2, 10)))
    else:
        Plot_prob.xaxis.set_major_locator(MaxNLocator(nbins=6))
    Plot_prob.xaxis.set_major_formatter(FuncFormatter(lambda v, pos: '%g' % v))
    Plot_prob.xaxis.set_minor_formatter(NullFormatter())
    Plot_prob.yaxis.set_minor_formatter(NullFormatter())
    canvas_prob.draw_idle()
    #The new limits become the "home" view of the toolbar
    toolbar_prob.update()

#Plot the data or data firs
def Plot_G2(xdata,ydata,color,labels):
    global g2

    Plot_g2.plot(xdata, ydata, color,label = labels,fillstyle = 'none')
    Plot_g2.legend(loc = 'lower left',frameon=True)
    Plot_g2.autoscale()

    #Set up the rescaling of the y-axis
    minX  = min(xdata)*0.95
    maxX  = max(xdata)*1.05
    Plot_g2.set_xlim([minX , maxX])

    #Set up the rescaling of the y-axis
    #(margin proportional to the data range: works also for data with the baseline at zero or negative values)
    if(len(g2) != 0):
        span = max(g2) - min(g2)
        if (span <= 0):
            span = abs(max(g2)) if max(g2) != 0 else 1
        minY  = min(g2) - 0.02*span
        maxY  = max(g2) + 0.02*span
        Plot_g2.set_ylim([minY , maxY])

    canvas_g2.draw_idle()
    toolbar_g2.update()

#Plot the error of the data fits. Limit code could be simplified but still works well
#Round a limit of the error axis to one significant digit (0 and non finite values are left unchanged)
def Round_Limit(value):
    if (not np.isfinite(value) or value == 0):
        return value
    return round(value, 0 - int(np.ceil(np.log10(abs(value)) - 1)))

def Plot_Error(xdata,ydata,color,labels):
    ydata = np.asarray(ydata, dtype=float)
    Plot_error.plot(xdata, ydata,color,label = labels,linestyle = 'none',marker = 'o' ,fillstyle = 'none')
    Plot_error.legend(loc = 'upper right',frameon=True)
    #Axis limits only from the finite values (a data point equal to 0 gives an infinite relative error)
    finite = ydata[np.isfinite(ydata)]
    if (len(finite) > 0):
        miny = Round_Limit(min(finite)*1.25)
        maxy = Round_Limit(max(finite)*1.25)
        if (miny < maxy):
            Plot_error.set_ylim([1.25*miny,1.25*maxy])
    Plot_error.ticklabel_format(style='sci', axis='y', scilimits=(0, 0))
    Plot_error.tick_params(axis='y', labelsize=9)
    canvas_Error.draw_idle()
    toolbar_Error.update()

#Button to update the beta and the  baseline range lines when the user changes the values
def Update():
    global tau_low,tau_high,beta,count_update
    tau_low = float(Entry_low.get())
    tau_high= float(Entry_high.get())
    beta = float(Entry_beta.get())
    count_update= count_update+1
    #Remove the old reference lines and draw the new ones (tau low, tau high, beta)
    for line in guide_lines:
        line.remove()
    guide_lines.clear()
    guide_lines.append(Plot_g2.axvline(x=tau_low, color='b', linestyle='--'))
    guide_lines.append(Plot_g2.axvline(x=tau_high, color='r', linestyle='--'))
    guide_lines.append(Plot_g2.axhline(y=beta, color='g', linestyle='--'))
    canvas_g2.draw_idle()

#Name of an output file: same folder and name of the data file plus a suffix (never overwrites the data file)
def Output_Name(suffix):
    root_name, ext = os.path.splitext(filename)
    return root_name + suffix

#Export the data of the L-curve (done automatically)
def Export_L_Curve(RegPar, Resid, SmoothNorm, Curvature, index_opt):
    def cell(v):
        text = str(float('%.4g' % v)) if np.isfinite(v) else "N/A"
        return text + " " * max(1, 11 - len(text))
    with open(Output_Name("_L_Curve.txt"), 'w') as fp:
        if (index_opt is not None):
            fp.write("Optimal Alpha (maximum curvature): " + str(float('%.3g' % RegPar[index_opt])) + "\n\n")
        #Columns separated by spaces (fixed width)
        fp.write(" Reg_Param  Residual   Smoothness Curvature\n\n")
        for index in range(len(RegPar)):
            fp.write(" " + "".join(cell(v) for v in (RegPar[index], Resid[index], SmoothNorm[index], Curvature[index])).rstrip() + "\n")
    return

#Copy of the results of the last analysis (tau, fit, error, R-dist and Prob, beta, method and alpha)
def Current_Fit_Data():
    #Alpha used by the method (NNLS: no regularization, the other methods do not use it)
    alpha_text = str(Entry_regularization.get()) if last_method in ("Contin", "REPES") else ("0" if last_method == "NNLS" else "N/A")
    #Probability of the size distribution (empty for the linear fit)
    prob = x if last_method in REG_METHODS else gamma_prob
    return {'method': last_method, 'alpha': alpha_text, 'beta': Beta_Data_Units(beta, B, data_normal),
            'tau': np.array(tau, dtype=float), 'Fit_data': np.array(Fit_data, dtype=float),
            'error': np.array(error, dtype=float), 'r_dist': np.array(r_dist, dtype=float),
            'prob': np.array(prob, dtype=float)}

#Write the fit data, error, R-dist, Prob and Tau of one analysis (dictionary made by Current_Fit_Data)
def Write_FitData(run, out_name):
    tau, Fit_data, error, r_dist, prob = run['tau'], run['Fit_data'], run['error'], run['r_dist'], run['prob']
    R_len = len(r_dist)
    Tau_len = len(tau)
    largest = max(Tau_len, R_len)

    #Columns separated by spaces (fixed width, empty cells where a column is shorter)
    #Three cases equal length, tau larger and R-size larger
    with open(out_name, 'w') as fp:
        fp.write(" Method: "+ run['method']+" Alpha: "+ run['alpha']+" "+" Beta: "+ str("{:.5e}".format(run['beta']))+" "+"\n\n")
        fp.write(" Tau       G2_Fit       Error      R-Size    Prob \n\n")

        for index in range(largest):
            #Account for when tau is larger than R
            if(index > R_len-1):
                fp.write(" "+str(float('%.5g' % tau[index]))+" "*(9-len(str(float('%.5g' % tau[index]))))+" "+str(float('%.5g' % Fit_data[index]))+" "*(9-len(str(float('%.5g' % Fit_data[index]))))+" "+str(float('%.4g' % error[index])) + " " * (10 - len(str(float('%.4g' % error[index])))) + " \n")

            elif(index > Tau_len-1):
                fp.write(" "+"         "+" "+"         "+" "+ "         "
                         + " " + str(float('%.5g' % r_dist[index])) + " " * (9 - len(str(float('%.5g' % r_dist[index]))))
                         + " " + str(float('%.5g' % prob[index])) + " " * (12 - len(str(float('%.5g' % prob[index]))))
                         + " \n")
            else:
                fp.write(" "+str(float('%.5g' % tau[index]))+" "*(9-len(str(float('%.5g' % tau[index]))))+" "+str(float('%.5g' % Fit_data[index]))+" "*(9-len(str(float('%.5g' % Fit_data[index]))))+" "+str(float('%.4g' % error[index])) + " " * (10 - len(str(float('%.4g' % error[index]))))
                         + " " + str(float('%.5g' % r_dist[index])) + " " * (9 - len(str(float('%.5g' % r_dist[index]))))
                         + " " + str(float('%.5g' % prob[index])) + " " * (12 - len(str(float('%.5g' % prob[index]))))
                         + " \n")
    return

#Export the fit data,error,R-dist, Prob and Tau from the multiangle algorithuim
def MultiExport():
    Write_FitData(Current_Fit_Data(), Output_Name("_FitData.txt"))

#Export the fit data, error, R-dist, Prob AND TAU in <file>_FitData_<method>.txt
#If the plots show more than one fit, the user chooses which one to export
def Export():
    if(not results_ready or len(fit_runs) == 0):
        raise ValueError("No results to export: press Run first.")
    def Write_Run(run):
        out_name = Output_Name("_FitData_" + run['method'].replace(' ', '_') + ".txt")
        Write_FitData(run, out_name)
        messagebox.showinfo("Export Fit", "Fit data (" + run['label'] + ") saved in:\n" + out_name)
    Choose_Run("Export Fit", Write_Run)
    return

#Export the parameters for the cumulant expansion, will spit out the parameters used for the generation of min and max size if a regularization method is selceted
#If the plots show more than one fit, the user chooses which one to export
def ExportParams():
    if(not results_ready or len(fit_runs) == 0):
        raise ValueError("No results to export: press Run first.")
    Choose_Run("Export Fit Parameters", Write_Fit_Params)
    return

#Call action with the analysis to export: directly if the plots show only one fit, otherwise the user chooses it from a list
def Choose_Run(title, action):
    if (len(fit_runs) == 1):
        action(fit_runs[0])
        return

    ChooseTop = Toplevel(root)
    ChooseTop.title(title)
    ChooseTop.transient(root)
    Label(ChooseTop, text="Choose the fit to export:", anchor='w').pack(fill='x', padx=10, pady=(10, 2))
    List_runs = Listbox(ChooseTop, width=75, height=min(len(fit_runs), 10), exportselection=False)
    for run in fit_runs:
        List_runs.insert(END, run['label'])
    List_runs.selection_set(END)
    List_runs.see(END)
    List_runs.pack(fill='both', expand=True, padx=10)

    def Confirm(event=None):
        chosen = List_runs.curselection()
        if (len(chosen) == 0):
            return
        run = fit_runs[chosen[0]]
        ChooseTop.destroy()
        action(run)

    Frame_choose = Frame(ChooseTop)
    Frame_choose.pack(pady=10)
    Button(Frame_choose, text="Export", width=10, command=Confirm).pack(side=LEFT, padx=5)
    Button(Frame_choose, text="Cancel", width=10, command=ChooseTop.destroy).pack(side=LEFT, padx=5)
    List_runs.bind('<Double-Button-1>', Confirm)
    ChooseTop.bind('<Return>', Confirm)
    ChooseTop.bind('<Escape>', lambda event: ChooseTop.destroy())
    ChooseTop.grab_set()
    List_runs.focus_set()
    return

#Write the cumulant parameters of one analysis in <file>_FitParam_<method>.txt and show them in a window
def Write_Fit_Params(run):
    #Mean decay rate (1/s), standard deviation (1/s), skewness and excess kurtosis of the decay-rate distribution
    mean, sigma, skew, kurt = Cumulant_Moments(run['Fit_Param'])
    values = [mean, sigma, skew, kurt]
    def fmt(v, width):
        text = str(float('%.3g' % v))
        return text + " " * max(1, width - len(text))

    out_name = Output_Name("_FitParam_" + run['method'].replace(' ', '_') + ".txt")
    with open(out_name, 'w') as fp:
        fp.write('Fit Parameters for Gamma Distribution \n')
        fp.write('Fit: ' + run['label'].split('. ', 1)[1] + '\n')
        #Columns separated by spaces (fixed width)
        fp.write(" " + "".join(h.ljust(13) for h in ("Mean_(1/s)", "Standard_Dev", "Skew", "Excess_Kurt")).rstrip() + "\n\n")
        fp.write(" " + "".join(fmt(v, 13) for v in values).rstrip() + "\n")

    ParamPop = 'Fit Parameters for Gamma Distribution (' + run['label'] + ')\n'
    ParamPop = ParamPop + " |Mean (1/s)  |Stand. Dev|Skew        |Excess Kurt"
    ParamPop = ParamPop + "\n |" + fmt(values[0], 12) + "|" + fmt(values[1], 15) + "|" + fmt(values[2], 15) + "|" + fmt(values[3], 14)
    ParamPop = ParamPop + "\n\nSaved in: " + os.path.basename(out_name)

    #Create a Window With Parameters
    ParamTop = Toplevel()
    ParamTop.title("Fit Parameters")
    Label(ParamTop, text=ParamPop, justify='left').pack(padx=10, pady=10)
    return

#Fnction to control the wait time of the function that clears outputs if thr inputs are changed
def  handle_wait(event):
    #cancel the old job
    if root._after_id is not None:
        root.after_cancel(root._after_id)
    #create a new job
    #Responds in 650 ms
    root._after_id = root.after(650,Clear)

#Update the G2 beta and tau lines (separate timer, so that it is not cancelled by handle_wait)
def handle_wait_Beta(event):
    #cancel the old job
    if root._after_id_beta is not None:
        root.after_cancel(root._after_id_beta)
    #create a new job
    #Respons in 1,000 ms
    root._after_id_beta = root.after(1000,Update)

#Function to clear the inputs when the plot type is changed
def DistTypeChanges(Input):
    Clear()
    return
#Function to clear the inputs when the plot type is changed
def TimeTypeChanges(Input):
    global TimeChange
    TimeChange = True
    LoadData()
    TimeChange = False
    return


#have counter for update
global count_update
count_update=0

#Set Up for the Inputs of the system
#Set up for the load data button
button_data = Button(root,text="No File")
button_data.place(height=30,width=210, x=130, y=0)
button_file = Button(root,text="Load Data", command= LoadData)
button_file.place(height=30,width=100, x=10, y=0)

#Set the time scale
time_type = list(TIME_FACTORS)
#Hold the value that the user selects
select_time_type = StringVar()
select_time_type.set('µs')

#Create the drop down menu and label
Drop_time_type = OptionMenu(root,select_time_type,*time_type,command= TimeTypeChanges)
Drop_time_type.config(width=20)
Drop_time_type.place(height=25,width=45, x=415, y=32)
Drop_time_type = Label(root, text = "Time:")
Drop_time_type.place(height=30,width=35 , x=375, y=30)


#Set up for the user to select the data type if it s g1 or g2
#g2: baseline different from zero (raw G2 or g2 = 1 + beta*g1^2); g2-1 and g1\u00b2: baseline at zero
dTypes = [
    DTYPE_G1SQ,
    DTYPE_G2M1,
    DTYPE_G2
]
#Hold the value that the user selects
select_dtype = StringVar()
select_dtype.set(DTYPE_G2)

#Create the drop down menu and label
Drop_dtype = OptionMenu(root,select_dtype,*dTypes)
Drop_dtype.config(width=20)
Drop_dtype.place(height=25,width=60, x= 425 , y=3)
Dtype_label = Label(root,text = "Data Type:")
Dtype_label.place(height=25,width=65, x= 355, y=0)

#Set up the wavelength entry
Entry_wavelength = Entry(root)
Entry_wavelength.place(height=25,width=110, x=10, y=60)
Entry_wavelength.insert(0,'637')
label_wavelength = Label(root,text="Wavelength (nm)")
label_wavelength.place(height=25,width=110, x=10, y=35)

#Bind the entries to the live updating algorithuim
#This is just used for the intializing of the entries
root._after_id = None
root._after_id_beta = None
Entry_wavelength.bind('<Key>',handle_wait)


#Set up for Refrative Input
Entry_refractive = Entry(root)
Entry_refractive.place(height=25,width=110, x=175, y=60)
Entry_refractive.insert(0,'1.333')
Entry_refractive.bind('<Key>',handle_wait)
label_refractive = Label(root,text="Refractive Index")
label_refractive.place(height=25,width=110, x=175, y=35)

#Set up for Viscosity Input
Entry_viscosity = Entry(root)
Entry_viscosity.place(height=25,width=110, x=340, y=110)
Entry_viscosity.insert(0,'0.001')
Entry_viscosity.bind('<Key>',handle_wait)
label_viscosity = Label(root,text="Viscosity (Pa*s)")
label_viscosity.place(height=25,width=110, x=340, y=85)

#Set up for scattering Input
Entry_scattering = Entry(root)
Entry_scattering.place(height=25,width=110, x=10, y=110)
Entry_scattering.insert(0,'90')
Entry_scattering.bind('<Key>',handle_wait)
label_scattering = Label(root,text="Scattering Angle ("+u"\N{DEGREE SIGN}"+')')
label_scattering.place(height=25,width=130, x=10, y=85)

#Set up for Temperate Input
Entry_temperant = Entry(root)
Entry_temperant.place(height=25,width=110, x=175, y=110)
Entry_temperant.insert(0,'25')
Entry_temperant.bind('<Key>',handle_wait)
label_temperant = Label(root,text = "Temperature ("+u"\N{DEGREE SIGN}"+'C)')
label_temperant.place(height=25,width=110, x=175, y=85)

#Button to export data fit data
Button_export = Button(root,text = 'Export Fit',command = Export)
Button_export.place(height=25, width=110, x = 350,  y =260)

#Button to export Params for Fits
Button_exportParams = Button(root,text = 'Export Fit Parameters', command = ExportParams)
Button_exportParams.place(height=25, width=140, x = 170,  y =260)

#Set up for choosing fitting method

#List of Fitting Methods to choose from
methods = [
    "Linear Fit",
    "Quad Fit",
    "Cubic Fit",
    "Quartic Fit",
    "NNLS",
    "Contin",
    "REPES",
    "DYNALS"
]
#Hold the value that the user selects
select_methods = StringVar()
select_methods.set("Choose...")

#Create the drop down menu and label
Drop_Methods = OptionMenu(root,select_methods,*methods,command=Drop_Fun)
Drop_Methods.config(width=20)
Drop_Methods.place(height=25,width=120, x=110, y=150)
label_methods = Label(root, text = "Choose Fitting\nAlgorithum      ")
label_methods.place(height=40,width=110, x=1, y=140)
label_methods_colon = Label(root, text = ":")
label_methods_colon.place(height=40,width=10, x=100, y=140)

#Create the Run Button
button_enter = Button(root, text="Run",padx=20,command= Run)
button_enter.place(height=25,width=60, x=340, y=150)

#Create the L-Curve button
button_Lcurve = Button(root,text = "L-Curve",command = LCurve)
button_Lcurve.place(height=25, width =80, x = 250, y = 150)

#Create the button for Multiple Angle
button_Multiple = Button(root,text = 'Multi-Angle',command = MultiAngle)
button_Multiple.place(height=25,width =100, x =30, y = 260)

#Create the Clear Button
button_clear = Button(root,text="Clear",padx=20, command = Clear)
button_clear.place(height=25,width=60, x=410, y=150)

#Set up the Regularization value holder
Entry_regularization = Entry(root)
Entry_regularization.place(height=25,width=60, x=110, y=225)
label_regularization = Label(root,text="Regularization\nParameter       ")
label_regularization.place(height=40,width=100, x=10, y=215)
label_regularization_colon = Label(root,text = ":")
label_regularization_colon.place(height=40,width=10, x=100, y=215)

#Set Up for the Number of Points holder
Entry_points = Entry(root)
Entry_points.place(height=25,width=110, x=350, y=185)
Entry_points.insert(0,'200')
label_points = Label(root , text="# of Points:")
label_points.place(height=25,width=70, x=280, y=185)

#Set up for a logorithmic size dist or normal
dist_type = [
    'Linear',
    'Logarithmic'
]

#Hold the value that the user selects
select_dist_type = StringVar()
select_dist_type.set('Logarithmic')

#Create the drop down menu and label
Drop_dist_type = OptionMenu(root,select_dist_type,*dist_type,command= DistTypeChanges)
Drop_dist_type.config(width=20)
Drop_dist_type.place(height=25,width=110, x=120, y=185)
label_dist_type = Label(root, text = "Choose Dist Type:")
label_dist_type.place(height=25,width=115, x=5, y=185)

#Set up for Min size
Entry_min = Entry(root)
Entry_min.place(height=25,width=55, x=270, y=225)
label_min = Label(root,text="Min Size(nm):")
label_min.place(height=25,width=90, x=180, y=225)

#Set Up for Max size
Entry_max = Entry(root)
Entry_max.place(height=25,width=55, x=420, y=225)
label_max = Label(root,text="Max Size(nm):")
label_max.place(height=25,width=90, x=330, y=225)

#Choose Beta
Entry_beta = Entry(root)
Entry_beta.place(height=25,width=150, x=550, y=25)
label_beta = Label(root,text="Choose Beta:")
label_beta.place(height=25,width=150, x=550, y=0)
Entry_beta.bind('<Key>',handle_wait_Beta)

#Enter the Low text entery
Entry_low = Entry(root)
Entry_low.place(height=25,width=150, x=700, y=25)
label_low = Label(root,text="Low tau:")
label_low.place(height=25,width=150, x=700, y=0)
Entry_low.bind('<Key>',handle_wait_Beta)

#Enter the High tau text entery
Entry_high = Entry(root)
Entry_high.place(height=25,width=150, x=850, y=25)
label_high = Label(root,text="High tau:")
label_high.place(height=25,width=150, x=850, y=0)
Entry_high.bind('<Key>',handle_wait_Beta)

#Enter button to allow for update of plots
#Update_button = Button(root,text='Update',command = Update)
#Update_button.place(height=25,width=100, x=850, y=25)

#Graph for the Size distribution
global Figure_g2, Plot_g2, canvas_g2

#Initialize the G2 plot
Figure_g2 = Figure(figsize=(5, 4),dpi=85)
#Width is x and y is height
Plot_g2 = Figure_g2.add_subplot(1,15 , (1,14))
Plot_g2.set_xscale('log')
Plot_g2.plot(tau, g2, color='red')
Plot_g2.set_title("Data")
Plot_g2.set_xlabel("Times (s)")
canvas_g2 = FigureCanvasTkAgg(Figure_g2, root)
canvas_g2.get_tk_widget().place(height=364,width=500, x=510, y=50)
toolbar_g2 = Add_Toolbar(canvas_g2, root, 'Data')
toolbar_g2.place(height=36, width=500, x=510, y=414)

#Initialize the Error Plot
global Figure_Error, Plot_error, canvas_Error
Figure_Error = Figure(dpi=85)
Plot_error = Figure_Error.add_subplot(1,15 , (1,14))
Figure_Error.subplots_adjust(bottom=0.2, top=0.86)
Plot_error.set_xscale('log')
#Plot_error.set_yscale('symlog')
Plot_error.tick_params(axis="y" , labelsize=9)
Plot_error.plot(tau, g2, 'ro', fillstyle='none')
Plot_error.set_title("Normal Error")
Plot_error.set_xlabel(" Times (s)")
Plot_error.yaxis.tick_left()
canvas_Error = FigureCanvasTkAgg(Figure_Error, root)
canvas_Error.get_tk_widget().place(height=239,width=500, x=510, y=450)
toolbar_Error = Add_Toolbar(canvas_Error, root, 'Normal_Error')
toolbar_Error.place(height=36, width=500, x=510, y=689)

#Move the tau low, tau high and beta lines of the Data plot with the mouse (the entries are updated)
#Not active while the pan or zoom tool of the toolbar is selected
drag_guide = {'index': None, 'cursor': None}
GUIDE_TOLERANCE = 6   #pixels

#Index of the guide line close to the mouse (0 tau low, 1 tau high, 2 beta), None if no line is close
def Guide_Line_Hit(event):
    if (len(guide_lines) < 3 or event.inaxes is not Plot_g2 or toolbar_g2.mode != ''):
        return None
    best, best_dist = None, GUIDE_TOLERANCE
    for index, line in enumerate(guide_lines):
        if (index < 2):
            pixel = Plot_g2.transData.transform((line.get_xdata()[0], Plot_g2.get_ylim()[0]))[0]
            dist = abs(pixel - event.x)
        else:
            pixel = Plot_g2.transData.transform((Plot_g2.get_xlim()[0], line.get_ydata()[0]))[1]
            dist = abs(pixel - event.y)
        if (dist < best_dist):
            best, best_dist = index, dist
    return best

def Set_Guide_Cursor(cursor):
    if (drag_guide['cursor'] != cursor):
        drag_guide['cursor'] = cursor
        canvas_g2.set_cursor(cursor)

def Guide_Press(event):
    if (event.button != 1):
        return
    drag_guide['index'] = Guide_Line_Hit(event)

def Guide_Motion(event):
    global tau_low, tau_high, beta
    index = drag_guide['index']
    if (index is None):
        #Only show which lines can be moved
        hit = Guide_Line_Hit(event)
        if (hit is None):
            if (drag_guide['cursor'] is not None and toolbar_g2.mode == ''):
                canvas_g2.set_cursor(Cursors.POINTER)
            drag_guide['cursor'] = None
        else:
            Set_Guide_Cursor(Cursors.RESIZE_HORIZONTAL if hit < 2 else Cursors.RESIZE_VERTICAL)
        return
    if (event.inaxes is not Plot_g2 or event.xdata is None):
        return
    if (index < 2):
        value = float('%.3g' % event.xdata)
        #tau low must stay below tau high
        other = float(guide_lines[1 - index].get_xdata()[0])
        if (value <= 0 or (index == 0 and value >= other) or (index == 1 and value <= other)):
            return
        guide_lines[index].set_xdata([value, value])
        entry = Entry_low if index == 0 else Entry_high
        entry.delete(0, 'end')
        entry.insert(0, str(value))
        if (index == 0):
            tau_low = value
        else:
            tau_high = value
    else:
        value = float('%.4g' % event.ydata)
        guide_lines[2].set_ydata([value, value])
        Entry_beta.delete(0, 'end')
        Entry_beta.insert(0, str("{:.3e}".format(value)))
        beta = value
    canvas_g2.draw_idle()

def Guide_Release(event):
    drag_guide['index'] = None

canvas_g2.mpl_connect('button_press_event', Guide_Press)
canvas_g2.mpl_connect('motion_notify_event', Guide_Motion)
canvas_g2.mpl_connect('button_release_event', Guide_Release)

global Figure_prob,Plot_prob,canvas_prob

#Initialize the Probility Plot
Figure_prob = Figure(figsize=(5, 4),dpi=85)
Plot_prob = Figure_prob.add_subplot(1, 1, 1)
Plot_prob.plot(tau, g2, color='red')
Plot_prob.set_title("Probability (Intensity)")
Plot_prob.set_xlabel("Particle Size (nm)")
canvas_prob = FigureCanvasTkAgg(Figure_prob, root)
canvas_prob.get_tk_widget().place(height=379,width=510, x=0, y=285)
toolbar_prob = Add_Toolbar(canvas_prob, root, 'Size_Distribution')
toolbar_prob.place(height=36, width=510, x=0, y=664)

#Display the Copyright
label_high = Label(root,text="(C) 2023 M. Salazar, H. Srivastav, A. Srivastava, S. Srivastava")
label_high.place(height=25,width=510, x=0, y=700)


#Help menu: manual, updates from GitHub, version
def Open_Manual():
    folder = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
    candidates = [os.path.join(folder, 'DLS GUI Manual.pdf'),
                  os.path.join(folder, '..', 'Resources', 'DLS GUI Manual.pdf'),
                  os.path.join(folder, 'share', 'DLS GUI Manual.pdf')]
    for path in candidates:
        if os.path.exists(path):
            if sys.platform == 'win32':
                os.startfile(path)
            else:
                import subprocess
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', path])
            return
    messagebox.showerror("DLS GUI Manual", "The manual (DLS GUI Manual.pdf) was not found.")

def Toggle_Auto_Update():
    settings = updater.Load_Settings()
    settings['auto_check'] = bool(auto_update_var.get())
    updater.Save_Settings(settings)

menubar = Menu(root)
help_menu = Menu(menubar, tearoff=0)
help_menu.add_command(label="User Manual", command=Open_Manual)
help_menu.add_separator()
help_menu.add_command(label="Check for Updates...", command=lambda: updater.Check_Now(root))
auto_update_var = BooleanVar(value=updater.Load_Settings().get('auto_check', True))
help_menu.add_checkbutton(label="Check for Updates at Start-up", variable=auto_update_var, command=Toggle_Auto_Update)
help_menu.add_command(label="Release Page", command=lambda: __import__('webbrowser').open(updater.RELEASES_PAGE))
help_menu.add_separator()
help_menu.add_command(label="About DLS GUI", command=lambda: updater.Show_About(root))
menubar.add_cascade(label="Help", menu=help_menu)
root.config(menu=menubar)

#Look for a newer version on GitHub (in background, silent if there is none or there is no internet)
updater.Start_Automatic_Check(root)

#Keep the GUI looping to account for changes in entries
root.mainloop()