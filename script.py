import subprocess
import sys

if __name__ == "__main__":
    print("Iniciando la nueva aplicación web con Streamlit...")
    try:
        subprocess.run(["streamlit", "run", "app.py"])
    except KeyboardInterrupt:
        print("\nAplicación detenida.")
    except Exception as e:
        print(f"Error al iniciar la aplicación: {e}")
