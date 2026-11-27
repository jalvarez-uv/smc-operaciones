# 💻 Guía para Descargar y Ejecutar SMC-Operaciones (Windows, Linux y macOS)

La aplicación **SMC-Operaciones** cuenta con compilación automática multiplataforma en **GitHub Actions**, generando paquetes portables listos para usar en **Windows**, **Linux** y **macOS**, sin necesidad de instalar Python.

---

## 📥 Paso 1: Descargar el Ejecutable desde GitHub Actions

1. Entra desde cualquier navegador a:  
   `https://github.com/jalvarez-uv/smc-operaciones/actions`
2. Haz clic en la última ejecución con check verde ✅ del flujo **"Compilar Ejecutables (Windows, Linux y macOS)"**.
3. Baja hasta la sección **Artifacts** y descarga el archivo correspondiente a tu sistema operativo:
   - **Windows (10 / 11):** `SMC_Operaciones_Windows_Portable`
   - **Linux (Ubuntu / Mint / Debian):** `SMC_Operaciones_Linux_Portable`
   - **macOS (Apple Silicon):** `SMC_Operaciones_macOS_Portable`

---

## 🖥️ Paso 2: Cómo Ejecutarlo en Cada Sistema Operativo

### 1. En Windows (`.exe`)
1. Haz clic derecho sobre el `.zip` descargado y elige **"Extraer todo..."**.
2. Abre la carpeta extraída y haz doble clic en **`SMC_Operaciones.exe`**.
3. *Primera ejecución (Windows SmartScreen):* Si aparece la alerta *"Windows protegió su PC"*, haz clic en **"Más información"** y luego en **"Ejecutar de todas formas"**.
4. Los datos y exportados se guardan en la carpeta `data/` al lado del ejecutable.

### 2. En Linux (Ubuntu / Linux Mint)
1. Descomprime el `.zip` descargado de GitHub Actions y luego el `.tar.gz` interno:
   ```bash
   tar -xzf SMC_Operaciones_Linux_Portable.tar.gz
   cd SMC_Operaciones
   chmod +x SMC_Operaciones
   ./SMC_Operaciones
   ```
2. Los datos y exportados se guardan en la carpeta `data/` dentro de `SMC_Operaciones/`.

### 3. En macOS (`.app`)
1. Descomprime el archivo `.zip` descargado y mueve **`SMC_Operaciones.app`** a tu carpeta **Aplicaciones** (o al Escritorio).
2. *Primera ejecución (Gatekeeper de macOS):* Como es una app interna sin firma comercial de Apple Developer, la primera vez haz **clic derecho -> Abrir** sobre `SMC_Operaciones.app` y confirma en **"Abrir"** (si macOS lo bloquea, ve a *Ajustes del Sistema -> Privacidad y seguridad* y haz clic en **"Abrir de todos modos"**).
3. En macOS, la base de datos (`smc_operaciones.db`) y todos los Excel/PDF generados se guardan automáticamente en:  
   `~/Documents/SMC_Operaciones/data/` (también accesible desde el botón **"Abrir Carpeta Exportados"** del menú lateral).

---

## 🛠️ Opción Alternativa: Ejecutar desde el Código Fuente (Todos los SO)

Si el equipo de TI desea modificar o integrar la aplicación:

- **Windows (PowerShell):**
  ```powershell
  git clone https://github.com/jalvarez-uv/smc-operaciones.git
  cd smc-operaciones
  python -m venv .venv
  .venv\Scripts\activate
  pip install -r requirements.txt
  python main.py
  ```

- **Linux (Ubuntu / Linux Mint):**
  ```bash
  sudo apt update && sudo apt install -y python3-venv python3-tk git
  git clone https://github.com/jalvarez-uv/smc-operaciones.git
  cd smc-operaciones
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  python main.py
  ```

- **macOS (Terminal):**
  ```bash
  git clone https://github.com/jalvarez-uv/smc-operaciones.git
  cd smc-operaciones
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  python main.py
  ```
