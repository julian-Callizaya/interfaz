import tkinter as tk
from tkinter import messagebox
import os
from datetime import datetime
import random
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from collections import deque
import socket
import threading # Para que la lectura del socket no congele la ventana

class InterfazSetPoint:
    def __init__(self):
        self.nombre_usuario = ""
        self.root = None
        self.entry_nombre = None
        self.entry_setpoint = None
        self.nombre_archivo = "registro_setpoints.txt"
        self.inicio = None 
        
        # --- CONFIGURACIÓN WIFI ---
        # ¡¡¡ CAMBIA ESTO POR LA IP QUE TE MUESTRE LA ESP32 EN EL MONITOR SERIAL !!!
        self.ESP_IP = "192.168.1.XX"  
        self.ESP_PORT = 8080
        
        self.cliente_socket = None
        self.conectado = False
        
        # VARIABLES PARA LA GRÁFICA
        self.datos_y = deque(maxlen=50) 
        self.linea_grafica = None
        self.canvas = None
        self.ventana_plot = None
        self.after_id = None
        
        # Buffer para guardar el último dato recibido
        self.ultimo_dato_sensor = 0.0

    def iniciar(self):
        self.conectar_esp32()
        
        self.root = tk.Tk()
        self.root.title("Inicio de Sesión - CoreMatrix S.R.L.")
        self.root.geometry("300x250")

        lbl_instruccion = tk.Label(self.root, text="Por favor, regístrese", font=("Arial", 12))
        lbl_instruccion.pack(pady=15)

        tk.Label(self.root, text="Nombre de usuario:").pack()
        self.entry_nombre = tk.Entry(self.root, width=25)
        self.entry_nombre.pack(pady=5)

        btn_ingresar = tk.Button(self.root, text="Ingresar", command=self.abrir_ventana_setpoint, bg="#DDDDDD")
        btn_ingresar.pack(pady=20)
        
        estado_txt = f"Conectado a {self.ESP_IP}" if self.conectado else "Sin conexión (Modo Simulación)"
        color_txt = "green" if self.conectado else "red"
        tk.Label(self.root, text=estado_txt, fg=color_txt, font=("Arial", 8)).pack(side=tk.BOTTOM, pady=5)

        self.root.mainloop()

    def conectar_esp32(self):
        try:
            self.cliente_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.cliente_socket.settimeout(0.2) # Timeout corto para no congelar
            self.cliente_socket.connect((self.ESP_IP, self.ESP_PORT))
            self.conectado = True
            print(f"Conectado a la ESP32 en {self.ESP_IP}")
        except Exception as e:
            self.conectado = False
            print(f"No se pudo conectar a la ESP32 ({e}). Usando modo simulación.")

    def abrir_ventana_setpoint(self):
        nombre = self.entry_nombre.get().strip()
        if nombre == "":
            messagebox.showwarning("Alerta", "Debes ingresar un nombre para continuar.")
        else:
            self.nombre_usuario = nombre
            self.inicio = datetime.now()
            self.root.withdraw() 
            self.ventana_control()

    def ventana_control(self):
        nueva_ventana = tk.Toplevel(self.root)
        nueva_ventana.title("Control de Set Point")
        nueva_ventana.geometry("450x500")
        nueva_ventana.protocol("WM_DELETE_WINDOW", self.cerrar_aplicacion)

        lbl_saludo = tk.Label(nueva_ventana, text=f"Bienvenido/a: {self.nombre_usuario}", font=("Arial", 10, "bold"), fg="blue")
        lbl_saludo.pack(pady=10)

        lbl_sp = tk.Label(nueva_ventana, text="Ingrese Set Point (0 - 100):", font=("Arial", 11))
        lbl_sp.pack(pady=5)

        self.entry_setpoint = tk.Entry(nueva_ventana, width=15, font=("Arial", 12))
        self.entry_setpoint.pack(pady=5)

        btn_enviar = tk.Button(nueva_ventana, text="Guardar y Enviar Set Point", command=self.procesar_datos, bg="#C1E1C1")
        btn_enviar.pack(pady=10)

        btn_grafica = tk.Button(nueva_ventana, text="📈 Monitor en Tiempo Real", command=self.abrir_grafica, bg="#ADD8E6", font=("Arial", 10, "bold"))
        btn_grafica.pack(pady=20, fill=tk.X, padx=50)

        btn_ver = tk.Button(nueva_ventana, text="Ver Historial de Registros", command=self.ver_historial, bg="#FFD700")
        btn_ver.pack(pady=10)

        btn_salir = tk.Button(nueva_ventana, text="SALIR", command=self.cerrar_aplicacion, fg="red")
        btn_salir.pack(pady=10, side=tk.BOTTOM)

    # --- LÓGICA DE GRÁFICOS ---
    def abrir_grafica(self):
        if self.ventana_plot is not None:
            return

        self.ventana_plot = tk.Toplevel(self.root)
        self.ventana_plot.title("Monitor de Sensores (WIFI)")
        self.ventana_plot.geometry("600x450")
        self.ventana_plot.protocol("WM_DELETE_WINDOW", self.cerrar_grafica)

        self.fig, self.ax = plt.subplots()
        self.ax.set_title("Datos recibidos de ESP32")
        self.ax.set_xlabel("Tiempo")
        self.ax.set_ylabel("Valor")
        self.ax.set_ylim(0, 110)
        self.ax.grid(True)

        for _ in range(50): self.datos_y.append(0)
        
        self.linea_grafica, = self.ax.plot(self.datos_y, 'r-')
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.ventana_plot)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.actualizar_grafica()

    def actualizar_grafica(self):
        nuevo_valor = self.leer_dato_sensor()
        self.datos_y.append(nuevo_valor)
        self.linea_grafica.set_ydata(self.datos_y)
        self.canvas.draw()

        if self.ventana_plot is not None:
            self.after_id = self.root.after(100, self.actualizar_grafica)

    def leer_dato_sensor(self):
        # Si estamos conectados, intentamos leer del socket
        if self.conectado:
            try:
                # Recibimos datos (esperamos un número seguido de \n)
                datos = self.cliente_socket.recv(1024).decode().strip()
                if datos:
                    # A veces llegan varios datos juntos "45\n46\n", tomamos el último
                    ultimo = datos.split('\n')[-1]
                    self.ultimo_dato_sensor = float(ultimo)
                    return self.ultimo_dato_sensor
            except socket.timeout:
                return self.ultimo_dato_sensor # Retorna el anterior si no llega nada nuevo rápido
            except Exception as e:
                print(f"Error leyendo socket: {e}")
                self.conectado = False
        
        # MODO SIMULACIÓN (Si no hay WiFi o se desconecta)
        ultimo = self.datos_y[-1] if self.datos_y else 0
        fluctuacion = random.uniform(-5, 5)
        nuevo = max(0, min(100, ultimo + fluctuacion))
        return nuevo

    def cerrar_grafica(self):
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.ventana_plot.destroy()
        self.ventana_plot = None
        plt.close(self.fig)

    # --- LÓGICA DE CONTROL ---
    def procesar_datos(self):
        dato = self.entry_setpoint.get().strip()
        try:
            valor_setpoint = float(dato)
            if valor_setpoint < 0 or valor_setpoint > 100:
                messagebox.showerror("Error", "El valor debe estar entre 0 y 100.")
            else:
                hora = datetime.now().strftime("%H:%M:%S")
                with open(self.nombre_archivo, "a", encoding="utf-8") as f:
                    f.write(f"[{hora}] {self.nombre_usuario}: {valor_setpoint}\n")
                
                # ENVIAR A ESP32
                if self.conectado:
                    try:
                        mensaje = f"{valor_setpoint}\n"
                        self.cliente_socket.send(mensaje.encode())
                        print(f"Enviado: {mensaje}")
                    except:
                        self.conectado = False
                        messagebox.showerror("Error", "Pérdida de conexión con ESP32")

                messagebox.showinfo("Éxito", f"Set Point {valor_setpoint} enviado.")
                self.entry_setpoint.delete(0, tk.END)
        except ValueError:
            messagebox.showerror("Error", "Debe ser un número.")

    def ver_historial(self):
        if os.path.exists(self.nombre_archivo):
            with open(self.nombre_archivo, "r", encoding="utf-8") as f:
                contenido = f.read()
            win = tk.Toplevel()
            win.title("Historial")
            txt = tk.Text(win)
            txt.insert(tk.END, contenido if contenido else "Vacío.")
            txt.pack()
        else:
            messagebox.showinfo("Info", "No hay historial.")

    def cerrar_aplicacion(self):
        if self.inicio:
            duracion = str(datetime.now() - self.inicio).split('.')[0]
            with open(self.nombre_archivo, "a", encoding="utf-8") as f:
                f.write(f"--- FIN: {self.nombre_usuario} | Tiempo: {duracion} ---\n")
        
        if self.conectado and self.cliente_socket:
            self.cliente_socket.close()
            
        self.root.destroy()
        os._exit(0)

if __name__ == "__main__":
    app = InterfazSetPoint()
    app.iniciar()