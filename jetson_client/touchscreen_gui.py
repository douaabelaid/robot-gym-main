"""
TOUCHSCREEN_GUI.PY - Modern Touch Interface for 3.5" HDMI Display
Replaces OpenCV windows with proper touch-friendly GUI
Designed for 480x320 resolution with large buttons and clear text
"""

import tkinter as tk
from tkinter import ttk, font
import threading
import time
import qrcode
from PIL import Image, ImageTk
import io
import os


class TouchScreenGUI:
    """
    Modern touchscreen interface for robot-gym system.
    
    Screens:
    1. Boot - Welcome message
    2. QR Code - Scan to connect
    3. Ready - System ready, waiting for lock
    4. Exercise - Active workout display
    5. Analysis - Post-workout summary
    """
    
    def __init__(self, config: dict = None):
        self.config = config or {}
        self.width = self.config.get('width', 480)
        self.height = self.config.get('height', 320)
        self.dashboard_url = self.config.get('dashboard_url', 'http://10.37.139.83:8080')
        
        # State variables
        self.current_screen = 'boot'
        self.rep_count = 0
        self.exercise = 'squat'
        self.phase = 'idle'
        self.errors = []
        self.locked = False
        self.fps = 0
        
        # Callbacks for main system
        self.callbacks = {
            'lock': None,
            'unlock': None,
            'reset': None,
            'quit': None,
        }
        
        self.setup_gui()
    
    def setup_gui(self):
        """Initialize tkinter GUI with touch-friendly design."""
        self.root = tk.Tk()
        self.root.title("Robot Gym")
        self.root.geometry(f"{self.width}x{self.height}")
        
        # Fullscreen on touchscreen
        self.root.attributes('-fullscreen', True)
        self.root.configure(bg='#0F0F19')
        
        # Hide cursor for clean look
        self.root.configure(cursor='none')
        
        # Setup fonts for different screen sizes
        self.fonts = {
            'title': font.Font(family='Arial', size=18, weight='bold'),
            'subtitle': font.Font(family='Arial', size=12, weight='normal'),
            'button': font.Font(family='Arial', size=14, weight='bold'),
            'rep_count': font.Font(family='Arial', size=48, weight='bold'),
            'small': font.Font(family='Arial', size=10),
        }
        
        # Color scheme
        self.colors = {
            'bg': '#0F0F19',
            'primary': '#00FFFF',  # Cyan
            'success': '#00FF00',  # Green  
            'warning': '#FFA500',  # Orange
            'error': '#FF0000',    # Red
            'white': '#FFFFFF',
            'dark': '#1E1E2E',
        }
        
        # Main container
        self.main_frame = tk.Frame(self.root, bg=self.colors['bg'])
        self.main_frame.pack(fill='both', expand=True)
        
        self.create_screens()
        self.show_screen('boot')
        
        # Bind touch events (treat as mouse for compatibility)
        self.root.bind('<Button-1>', self.on_touch)
        
        print("✅ TouchScreen GUI initialized")
    
    def create_screens(self):
        """Create all GUI screens."""
        self.screens = {}
        
        # Boot Screen
        self.screens['boot'] = self.create_boot_screen()
        
        # QR Code Screen  
        self.screens['qr'] = self.create_qr_screen()
        
        # Ready Screen
        self.screens['ready'] = self.create_ready_screen()
        
        # Exercise Screen
        self.screens['exercise'] = self.create_exercise_screen()
        
        # Analysis Screen
        self.screens['analysis'] = self.create_analysis_screen()
    
    def create_boot_screen(self):
        """Boot/Welcome screen with loading message."""
        frame = tk.Frame(self.main_frame, bg=self.colors['bg'])
        
        # Title
        title = tk.Label(frame, text="ROBOT GYM", 
                        font=self.fonts['title'], 
                        fg=self.colors['primary'], 
                        bg=self.colors['bg'])
        title.pack(pady=(40, 20))
        
        # Version
        version = tk.Label(frame, text="v2.0 - Jetson Nano", 
                          font=self.fonts['subtitle'], 
                          fg=self.colors['white'], 
                          bg=self.colors['bg'])
        version.pack(pady=5)
        
        # Status message
        self.boot_status = tk.Label(frame, text="Initializing system...", 
                                   font=self.fonts['subtitle'], 
                                   fg=self.colors['warning'], 
                                   bg=self.colors['bg'])
        self.boot_status.pack(pady=30)
        
        # Hardware status
        self.hw_status = tk.Frame(frame, bg=self.colors['bg'])
        self.hw_status.pack(pady=20)
        
        # Progress dots animation
        self.progress_dots = tk.Label(frame, text="●●●", 
                                     font=self.fonts['button'], 
                                     fg=self.colors['primary'], 
                                     bg=self.colors['bg'])
        self.progress_dots.pack(pady=20)
        
        return frame
    
    def create_qr_screen(self):
        """QR code screen for dashboard connection."""
        frame = tk.Frame(self.main_frame, bg=self.colors['bg'])
        
        # Header
        header = tk.Label(frame, text="Scan QR to Open Dashboard", 
                         font=self.fonts['subtitle'], 
                         fg=self.colors['primary'], 
                         bg=self.colors['bg'])
        header.pack(pady=20)
        
        # QR Code
        self.qr_label = tk.Label(frame, bg=self.colors['bg'])
        self.qr_label.pack(pady=10)
        self.generate_qr_image()
        
        # URL text
        url_label = tk.Label(frame, text=self.dashboard_url, 
                            font=self.fonts['small'], 
                            fg=self.colors['warning'], 
                            bg=self.colors['bg'])
        url_label.pack(pady=5)
        
        # Instructions
        instructions = tk.Frame(frame, bg=self.colors['bg'])
        instructions.pack(pady=20)
        
        steps = [
            "1. Open dashboard on phone",
            "2. Stand in front of camera", 
            "3. Click LOCK to begin"
        ]
        
        for step in steps:
            step_label = tk.Label(instructions, text=step, 
                                 font=self.fonts['small'], 
                                 fg=self.colors['success'], 
                                 bg=self.colors['bg'])
            step_label.pack(anchor='w', padx=20)
        
        return frame
    
    def create_ready_screen(self):
        """System ready screen - waiting for user."""
        frame = tk.Frame(self.main_frame, bg=self.colors['bg'])
        
        # Status
        status = tk.Label(frame, text="SYSTEM READY", 
                         font=self.fonts['title'], 
                         fg=self.colors['success'], 
                         bg=self.colors['bg'])
        status.pack(pady=30)
        
        # Camera status
        self.camera_status = tk.Label(frame, text="Camera: Active", 
                                     font=self.fonts['subtitle'], 
                                     fg=self.colors['white'], 
                                     bg=self.colors['bg'])
        self.camera_status.pack(pady=10)
        
        # Instructions
        instruction = tk.Label(frame, text="Stand in front of camera\nand use dashboard to start", 
                              font=self.fonts['subtitle'], 
                              fg=self.colors['primary'], 
                              bg=self.colors['bg'], 
                              justify='center')
        instruction.pack(pady=20)
        
        # Manual controls (for debugging)
        controls = tk.Frame(frame, bg=self.colors['bg'])
        controls.pack(pady=20)
        
        self.lock_btn = tk.Button(controls, text="LOCK", 
                                 font=self.fonts['button'],
                                 bg=self.colors['success'], 
                                 fg='black',
                                 width=8, height=2,
                                 command=self.manual_lock)
        self.lock_btn.pack(side='left', padx=10)
        
        self.quit_btn = tk.Button(controls, text="QUIT", 
                                 font=self.fonts['button'],
                                 bg=self.colors['error'], 
                                 fg='white',
                                 width=8, height=2,
                                 command=self.manual_quit)
        self.quit_btn.pack(side='left', padx=10)
        
        return frame
    
    def create_exercise_screen(self):
        """Active exercise screen with rep counter."""
        frame = tk.Frame(self.main_frame, bg=self.colors['bg'])
        
        # Exercise header
        self.exercise_title = tk.Label(frame, text="SQUAT", 
                                      font=self.fonts['title'], 
                                      fg=self.colors['primary'], 
                                      bg=self.colors['bg'])
        self.exercise_title.pack(pady=20)
        
        # Rep counter (big and prominent)
        self.rep_display = tk.Label(frame, text="0", 
                                   font=self.fonts['rep_count'], 
                                   fg=self.colors['success'], 
                                   bg=self.colors['bg'])
        self.rep_display.pack(pady=30)
        
        rep_label = tk.Label(frame, text="REPETITIONS", 
                           font=self.fonts['subtitle'], 
                           fg=self.colors['white'], 
                           bg=self.colors['bg'])
        rep_label.pack()
        
        # Phase indicator
        self.phase_display = tk.Label(frame, text="READY", 
                                     font=self.fonts['button'], 
                                     fg=self.colors['warning'], 
                                     bg=self.colors['dark'],
                                     padx=20, pady=5)
        self.phase_display.pack(pady=20)
        
        # Error display
        self.error_display = tk.Label(frame, text="", 
                                     font=self.fonts['small'], 
                                     fg=self.colors['error'], 
                                     bg=self.colors['bg'],
                                     wraplength=400,
                                     justify='center')
        self.error_display.pack(pady=10)
        
        # Bottom controls
        controls = tk.Frame(frame, bg=self.colors['bg'])
        controls.pack(side='bottom', fill='x', pady=10)
        
        self.unlock_btn = tk.Button(controls, text="UNLOCK", 
                                   font=self.fonts['small'],
                                   bg=self.colors['warning'], 
                                   fg='black',
                                   command=self.manual_unlock)
        self.unlock_btn.pack(side='left', padx=10)
        
        self.reset_btn = tk.Button(controls, text="RESET", 
                                  font=self.fonts['small'],
                                  bg=self.colors['error'], 
                                  fg='white',
                                  command=self.manual_reset)
        self.reset_btn.pack(side='right', padx=10)
        
        return frame
    
    def create_analysis_screen(self):
        """Post-workout analysis screen."""
        frame = tk.Frame(self.main_frame, bg=self.colors['bg'])
        
        # Title
        title = tk.Label(frame, text="WORKOUT COMPLETE", 
                        font=self.fonts['title'], 
                        fg=self.colors['success'], 
                        bg=self.colors['bg'])
        title.pack(pady=20)
        
        # Stats container
        self.stats_frame = tk.Frame(frame, bg=self.colors['bg'])
        self.stats_frame.pack(pady=20)
        
        # Action buttons
        actions = tk.Frame(frame, bg=self.colors['bg'])
        actions.pack(side='bottom', pady=20)
        
        new_btn = tk.Button(actions, text="NEW SESSION", 
                           font=self.fonts['button'],
                           bg=self.colors['success'], 
                           fg='black',
                           width=12,
                           command=self.new_session)
        new_btn.pack(side='left', padx=10)
        
        quit_btn = tk.Button(actions, text="EXIT", 
                            font=self.fonts['button'],
                            bg=self.colors['error'], 
                            fg='white',
                            width=12,
                            command=self.manual_quit)
        quit_btn.pack(side='right', padx=10)
        
        return frame
    
    def generate_qr_image(self):
        """Generate QR code image for dashboard URL."""
        try:
            qr = qrcode.QRCode(box_size=4, border=2)
            qr.add_data(self.dashboard_url)
            qr.make(fit=True)
            
            # Generate PIL image
            qr_pil = qr.make_image(fill_color="black", back_color="white")
            qr_pil = qr_pil.resize((200, 200))  # Fit touchscreen
            
            # Convert to Tkinter format
            self.qr_image = ImageTk.PhotoImage(qr_pil)
            self.qr_label.configure(image=self.qr_image)
            
        except Exception as e:
            print(f"⚠️ QR generation failed: {e}")
            self.qr_label.configure(text="QR Error", fg=self.colors['error'])
    
    def show_screen(self, screen_name):
        """Switch to specified screen."""
        # Hide all screens
        for screen in self.screens.values():
            screen.pack_forget()
        
        # Show target screen
        if screen_name in self.screens:
            self.screens[screen_name].pack(fill='both', expand=True)
            self.current_screen = screen_name
            print(f"📱 GUI Screen: {screen_name}")
        else:
            print(f"⚠️ Unknown screen: {screen_name}")
    
    def update_boot_status(self, message: str, hw_status: dict = None):
        """Update boot screen with status messages."""
        if self.current_screen == 'boot':
            self.boot_status.configure(text=message)
            
            if hw_status:
                # Clear previous status
                for widget in self.hw_status.winfo_children():
                    widget.destroy()
                
                # Add hardware status
                for device, status in hw_status.items():
                    color = self.colors['success'] if status else self.colors['error']
                    icon = "✅" if status else "❌"
                    
                    hw_label = tk.Label(self.hw_status, 
                                       text=f"{icon} {device}", 
                                       font=self.fonts['small'], 
                                       fg=color, 
                                       bg=self.colors['bg'])
                    hw_label.pack()
            
            self.root.update()
    
    def update_exercise_display(self, rep_count: int, exercise: str, 
                              phase: str, errors: list, locked: bool):
        """Update exercise screen with current workout data."""
        if self.current_screen == 'exercise':
            # Update rep counter
            self.rep_display.configure(text=str(rep_count))
            
            # Update exercise title
            self.exercise_title.configure(text=exercise.upper())
            
            # Update phase with color coding
            phase_colors = {
                'ascending': self.colors['success'],
                'descending': self.colors['warning'], 
                'top': self.colors['success'],
                'bottom': self.colors['primary'],
                'idle': self.colors['white']
            }
            
            phase_color = phase_colors.get(phase.lower(), self.colors['white'])
            self.phase_display.configure(text=phase.upper(), fg=phase_color)
            
            # Update errors
            if errors:
                error_text = " | ".join(e.replace('_', ' ').upper() for e in errors[:2])
                self.error_display.configure(text=f"⚠️ {error_text}")
            else:
                self.error_display.configure(text="")
            
            # Update button states
            self.unlock_btn.configure(state='normal' if locked else 'disabled')
    
    def update_analysis(self, stats: dict):
        """Update analysis screen with workout statistics."""
        if self.current_screen == 'analysis':
            # Clear previous stats
            for widget in self.stats_frame.winfo_children():
                widget.destroy()
            
            # Display key statistics
            reps = stats.get('rep_count', 0)
            exercise = stats.get('exercise', 'exercise')
            duration = stats.get('duration_mins', 0)
            
            stats_data = [
                (f"{reps} {exercise.upper()}", self.colors['success']),
                (f"{duration:.1f} minutes", self.colors['white']),
                ("Great work!", self.colors['primary'])
            ]
            
            for text, color in stats_data:
                stat_label = tk.Label(self.stats_frame, text=text,
                                     font=self.fonts['subtitle'],
                                     fg=color, bg=self.colors['bg'])
                stat_label.pack(pady=5)
    
    def set_callback(self, action: str, callback):
        """Set callback function for GUI actions."""
        if action in self.callbacks:
            self.callbacks[action] = callback
    
    def manual_lock(self):
        """Handle manual lock button press."""
        if self.callbacks['lock']:
            self.callbacks['lock']()
    
    def manual_unlock(self):
        """Handle manual unlock button press.""" 
        if self.callbacks['unlock']:
            self.callbacks['unlock']()
    
    def manual_reset(self):
        """Handle manual reset button press."""
        if self.callbacks['reset']:
            self.callbacks['reset']()
    
    def manual_quit(self):
        """Handle manual quit button press."""
        if self.callbacks['quit']:
            self.callbacks['quit']()
    
    def new_session(self):
        """Start new workout session."""
        self.show_screen('qr')
    
    def on_touch(self, event):
        """Handle touch screen events."""
        # Basic touch feedback (could add haptic later)
        pass
    
    def start_progress_animation(self):
        """Start animated progress dots on boot screen."""
        def animate():
            dots = ["●", "●●", "●●●", "●●●●"]
            i = 0
            while self.current_screen == 'boot':
                if hasattr(self, 'progress_dots'):
                    self.progress_dots.configure(text=dots[i % len(dots)])
                    self.root.update()
                time.sleep(0.5)
                i += 1
        
        threading.Thread(target=animate, daemon=True).start()
    
    def run(self):
        """Start GUI main loop."""
        self.start_progress_animation()
        self.root.mainloop()
    
    def close(self):
        """Clean shutdown."""
        self.root.quit()
        self.root.destroy()
        print("✅ TouchScreen GUI closed")


# ── Test function ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    import time
    
    # Test GUI
    gui = TouchScreenGUI({
        'dashboard_url': 'http://192.168.1.100:8080',
        'width': 800,
        'height': 480
    })
    
    # Test callbacks
    def test_lock():
        print("🔒 Lock triggered")
        gui.show_screen('exercise')
        gui.update_exercise_display(5, 'squat', 'descending', ['knee_valgus'], True)
    
    def test_unlock():
        print("🔓 Unlock triggered")
        gui.show_screen('analysis')
        gui.update_analysis({'rep_count': 10, 'exercise': 'squat', 'duration_mins': 2.5})
    
    gui.set_callback('lock', test_lock)
    gui.set_callback('unlock', test_unlock)
    gui.set_callback('quit', gui.close)
    
    # Simulate boot sequence
    gui.update_boot_status("Loading camera...", {'Camera': True, 'Audio': True, 'Servo': False})
    
    # Switch to QR after 3 seconds
    def switch_to_qr():
        time.sleep(3)
        gui.show_screen('qr')
    
    threading.Thread(target=switch_to_qr, daemon=True).start()
    
    gui.run()