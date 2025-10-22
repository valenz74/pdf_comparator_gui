# pdf_comparator_ignore_cover.py
import os
import cv2
import numpy as np
from pdf2image import convert_from_path
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import fitz
from datetime import datetime

class PDFContentComparator:
    def __init__(self, similarity_threshold=0.75, ignore_first_page=True):
        self.similarity_threshold = similarity_threshold
        self.ignore_first_page = ignore_first_page
        
    def is_valid_pdf(self, pdf_path):
        """Verifica si el PDF es válido usando PyMuPDF"""
        try:
            with fitz.open(pdf_path) as doc:
                page_count = len(doc)
                if page_count == 0:
                    return False, "PDF vacío"
                return True, f"Válido ({page_count} páginas)"
        except Exception as e:
            return False, f"PDF corrupto o protegido: {str(e)}"
    
    def pdf_to_images_safe(self, pdf_path, dpi=150):
        """Convierte PDF a imágenes, ignorando la primera página si es portada"""
        try:
            is_valid, message = self.is_valid_pdf(pdf_path)
            if not is_valid:
                raise Exception(f"PDF no válido: {message}")
            
            # Obtener información del PDF
            with fitz.open(pdf_path) as doc:
                total_pages = len(doc)
                
            # Determinar qué páginas convertir
            if self.ignore_first_page and total_pages > 1:
                # Ignorar primera página (portada) y convertir páginas 2-4
                first_page = 2
                last_page = min(4, total_pages)  # Máximo 3 páginas de contenido
                pages_to_convert = list(range(first_page, last_page + 1))
            else:
                # Convertir desde la primera página
                first_page = 1
                last_page = min(3, total_pages)  # Máximo 3 páginas
                pages_to_convert = list(range(first_page, last_page + 1))
            
            if not pages_to_convert:
                raise Exception("No hay páginas para convertir después de ignorar la portada")
            
            images = []
            for page_num in pages_to_convert:
                try:
                    page_images = convert_from_path(
                        pdf_path, 
                        dpi=dpi, 
                        first_page=page_num, 
                        last_page=page_num
                    )
                    images.extend(page_images)
                except Exception as e:
                    print(f"Advertencia: No se pudo convertir página {page_num}: {e}")
                    continue
            
            if not images:
                raise Exception("No se pudieron generar imágenes del PDF")
                
            # Convertir a escala de grises y estandarizar tamaño
            processed_images = []
            for img in images:
                gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
                # Redimensionar a tamaño estándar
                standardized = cv2.resize(gray, (600, 800))
                processed_images.append(standardized)
                
            return processed_images
            
        except Exception as e:
            raise Exception(f"No se pudo procesar {Path(pdf_path).name}: {str(e)}")
    
    def detect_cover_page(self, image):
        """Intenta detectar automáticamente si una página es portada"""
        # Método simple: verificar si hay mucho texto o es principalmente gráficos/logo
        # Una portada típicamente tiene menos densidad de texto
        try:
            # Usar OCR para detectar cantidad de texto (requeriría pytesseract)
            # Por ahora, usar un método simple basado en bordes/contornos
            edges = cv2.Canny(image, 50, 150)
            edge_density = np.sum(edges) / (image.shape[0] * image.shape[1])
            
            # Las portadas suelen tener menos densidad de bordes (menos texto)
            return edge_density < 0.1  # Umbral empírico
        except:
            # Si falla la detección, asumir que no es portada
            return False
    
    def compare_images_optimized(self, img1, img2):
        """Compara dos imágenes usando método optimizado"""
        if img1.shape != img2.shape:
            img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))
        
        # Método 1: Diferencia absoluta
        difference_abs = cv2.absdiff(img1, img2)
        similarity_abs = 1 - (np.mean(difference_abs) / 255)
        
        # Método 2: Template Matching
        try:
            result = cv2.matchTemplate(img1, img2, cv2.TM_CCOEFF_NORMED)
            similarity_template = np.max(result)
        except:
            similarity_template = similarity_abs
        
        # Combinar métodos
        final_similarity = (similarity_abs * 0.4 + similarity_template * 0.6)
        
        return final_similarity
    
    def compare_pdfs_optimized(self, pdf1_path, pdf2_path):
        """Comparación optimizada que ignora portadas"""
        try:
            images1 = self.pdf_to_images_safe(pdf1_path)
            images2 = self.pdf_to_images_safe(pdf2_path)
            
            if not images1 or not images2:
                return False, 0.0, "No se pudieron generar imágenes"
            
            # Comparar páginas disponibles
            min_pages = min(len(images1), len(images2))
            if min_pages == 0:
                return False, 0.0, "No hay páginas para comparar"
            
            total_similarity = 0
            for i in range(min_pages):
                similarity = self.compare_images_optimized(images1[i], images2[i])
                total_similarity += similarity
            
            avg_similarity = total_similarity / min_pages
            is_similar = avg_similarity >= self.similarity_threshold
            
            return is_similar, avg_similarity, f"Comparadas {min_pages} páginas"
            
        except Exception as e:
            return False, 0.0, f"Error: {str(e)}"

class PDFComparatorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Comparador de PDFs - Ignorar Portadas")
        self.root.geometry("1000x800")
        
        self.selected_pdfs = []
        self.search_folder = None
        self.comparator = PDFContentComparator(ignore_first_page=True)  # Por defecto ignorar portadas
        
        self.setup_ui()
    
    def setup_ui(self):
        # Frame principal
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configurar grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # Título
        title_label = ttk.Label(main_frame, 
                               text="Comparador de PDFs - Ignorar Portadas Automáticamente", 
                               font=("Arial", 14, "bold"),
                               justify=tk.CENTER)
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 15))
        
        # Descripción
        desc_text = (
            "🔍 ESTE COMPARADOR IGNORA AUTOMÁTICAMENTE LAS PORTADAS:\n\n"
            "✅ CARACTERÍSTICAS MEJORADAS:\n"
            "• Ignora la primera página (portada genérica)\n"
            "• Compara solo las páginas con respuestas (páginas 2-4)\n"
            "• Optimizado para detectar similitud en contenido real\n"
            "• Maneja casos donde no hay portada\n\n"
            "🎯 FUNCIONAMIENTO:\n"
            "• Si el PDF tiene >1 página: ignora página 1\n"
            "• Compara páginas 2, 3 y 4 (máximo 3 páginas)\n"
            "• Si el PDF tiene 1 página: compara esa página\n"
            "• Enfocado en el contenido de respuestas, no en portadas"
        )
        
        desc_label = ttk.Label(main_frame, text=desc_text, justify=tk.LEFT)
        desc_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(0, 20))
        
        # Panel de selección
        selection_frame = ttk.LabelFrame(main_frame, text="Selección de Archivos", padding="10")
        selection_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        selection_frame.columnconfigure(1, weight=1)
        
        # PDFs a verificar
        ttk.Label(selection_frame, text="PDFs a verificar:").grid(row=0, column=0, sticky=tk.W, pady=5)
        
        pdfs_frame = ttk.Frame(selection_frame)
        pdfs_frame.grid(row=0, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        self.pdfs_listbox = tk.Listbox(pdfs_frame, height=4, selectmode=tk.EXTENDED)
        pdfs_scrollbar = ttk.Scrollbar(pdfs_frame, orient=tk.VERTICAL, command=self.pdfs_listbox.yview)
        self.pdfs_listbox.configure(yscrollcommand=pdfs_scrollbar.set)
        
        self.pdfs_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        pdfs_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Botones de selección
        selection_buttons_frame = ttk.Frame(selection_frame)
        selection_buttons_frame.grid(row=1, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Button(selection_buttons_frame, text="➕ Agregar PDFs", 
                  command=self.select_pdfs).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(selection_buttons_frame, text="➖ Quitar Seleccionados", 
                  command=self.remove_selected_pdfs).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(selection_buttons_frame, text="🗑️ Limpiar Todo", 
                  command=self.clear_all_pdfs).pack(side=tk.LEFT)
        
        self.pdfs_count_label = ttk.Label(selection_frame, text="0 PDFs seleccionados")
        self.pdfs_count_label.grid(row=1, column=0, sticky=tk.W, pady=5)
        
        # Carpeta de búsqueda
        ttk.Label(selection_frame, text="Carpeta con PDFs:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.folder_entry = ttk.Entry(selection_frame)
        self.folder_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5, padx=(5, 5))
        ttk.Button(selection_frame, text="📁 Seleccionar Carpeta", command=self.select_search_folder).grid(row=2, column=2, pady=5)
        
        # Configuración
        config_frame = ttk.LabelFrame(main_frame, text="Configuración Avanzada", padding="10")
        config_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)
        config_frame.columnconfigure(1, weight=1)
        
        # Umbral de similitud
        ttk.Label(config_frame, text="Umbral de similitud:").grid(row=0, column=0, sticky=tk.W, pady=5)
        
        self.threshold_var = tk.DoubleVar(value=0.75)
        threshold_frame = ttk.Frame(config_frame)
        threshold_frame.grid(row=0, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Scale(threshold_frame, from_=0.50, to=1.00, variable=self.threshold_var, 
                 orient=tk.HORIZONTAL, length=300).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        self.threshold_label = ttk.Label(threshold_frame, text="0.75")
        self.threshold_label.pack(side=tk.RIGHT, padx=(10, 0))
        
        def update_threshold_label(*args):
            self.threshold_label.config(text=f"{self.threshold_var.get():.2f}")
        
        self.threshold_var.trace('w', update_threshold_label)
        
        # Opción para ignorar portadas
        self.ignore_cover_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(config_frame, text="Ignorar automáticamente la primera página (portada)", 
                       variable=self.ignore_cover_var).grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5)
        
        # Presets de sensibilidad
        ttk.Label(config_frame, text="Preconfiguraciones:").grid(row=2, column=0, sticky=tk.W, pady=5)
        preset_frame = ttk.Frame(config_frame)
        preset_frame.grid(row=2, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Button(preset_frame, text="Muy Sensible (0.65)", 
                  command=lambda: self.threshold_var.set(0.65)).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(preset_frame, text="Sensible (0.75)", 
                  command=lambda: self.threshold_var.set(0.75)).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(preset_frame, text="Estricto (0.85)", 
                  command=lambda: self.threshold_var.set(0.85)).pack(side=tk.LEFT)
        
        # Botones de control
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=4, column=0, columnspan=3, pady=15)
        
        self.compare_btn = ttk.Button(button_frame, text="🔍 INICIAR COMPARACIÓN MEJORADA", 
                                     command=self.start_comparison)
        self.compare_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_btn = ttk.Button(button_frame, text="⏹️ DETENER", 
                                  command=self.stop_comparison, state='disabled')
        self.stop_btn.pack(side=tk.LEFT)
        
        # Progress bar
        self.progress = ttk.Progressbar(main_frame, mode='determinate')
        self.progress.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        # Contadores
        stats_frame = ttk.Frame(main_frame)
        stats_frame.grid(row=6, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        
        self.status_label = ttk.Label(stats_frame, text="Esperando para iniciar...")
        self.status_label.pack(side=tk.LEFT)
        
        self.progress_label = ttk.Label(stats_frame, text="")
        self.progress_label.pack(side=tk.RIGHT)
        
        # Área de resultados
        results_frame = ttk.LabelFrame(main_frame, text="Resultados Detallados", padding="10")
        results_frame.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)
        
        # Texto de resultados con scrollbar
        self.results_text = tk.Text(results_frame, height=20, wrap=tk.WORD, font=("Consolas", 9))
        scrollbar = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.results_text.yview)
        self.results_text.configure(yscrollcommand=scrollbar.set)
        
        self.results_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # Configurar expansión
        main_frame.rowconfigure(7, weight=1)
        
        # Variable para controlar la ejecución
        self.is_running = False
    
    def select_pdfs(self):
        files = filedialog.askopenfilenames(
            title="Seleccionar PDFs a verificar",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if files:
            for file_path in files:
                if file_path not in self.selected_pdfs:
                    self.selected_pdfs.append(file_path)
                    self.pdfs_listbox.insert(tk.END, Path(file_path).name)
            
            self.update_pdfs_count()
    
    def remove_selected_pdfs(self):
        selected_indices = self.pdfs_listbox.curselection()
        for index in reversed(selected_indices):
            self.selected_pdfs.pop(index)
            self.pdfs_listbox.delete(index)
        
        self.update_pdfs_count()
    
    def clear_all_pdfs(self):
        self.selected_pdfs.clear()
        self.pdfs_listbox.delete(0, tk.END)
        self.update_pdfs_count()
    
    def update_pdfs_count(self):
        count = len(self.selected_pdfs)
        self.pdfs_count_label.config(text=f"{count} PDFs seleccionados")
    
    def select_search_folder(self):
        folder = filedialog.askdirectory(title="Seleccionar carpeta con PDFs para comparar")
        if folder:
            self.search_folder = folder
            self.folder_entry.delete(0, tk.END)
            self.folder_entry.insert(0, folder)
    
    def log_message(self, message):
        self.results_text.insert(tk.END, message + "\n")
        self.results_text.see(tk.END)
        self.root.update_idletasks()
    
    def update_progress(self, current, total, message):
        if total > 0:
            self.progress['value'] = (current / total) * 100
        self.progress_label.config(text=f"{current}/{total} ({self.progress['value']:.1f}%)")
        self.status_label.config(text=message)
        self.root.update_idletasks()
    
    def stop_comparison(self):
        self.is_running = False
        self.log_message("\n🛑 Comparación detenida por el usuario")
    
    def start_comparison(self):
        if not self.selected_pdfs:
            messagebox.showerror("Error", "Por favor selecciona al menos un PDF para verificar")
            return
        
        if not self.search_folder:
            messagebox.showerror("Error", "Por favor selecciona la carpeta con PDFs para comparar")
            return
        
        # Configurar
        self.comparator.similarity_threshold = self.threshold_var.get()
        self.comparator.ignore_first_page = self.ignore_cover_var.get()
        self.is_running = True
        
        # Deshabilitar/habilitar botones
        self.compare_btn.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.progress['value'] = 0
        self.results_text.delete(1.0, tk.END)
        
        # Ejecutar en hilo separado
        thread = threading.Thread(target=self.run_improved_comparison)
        thread.daemon = True
        thread.start()
    
    def run_improved_comparison(self):
        try:
            search_path = Path(self.search_folder)
            
            if not search_path.exists():
                self.log_message("❌ ERROR: La carpeta no existe")
                return
            
            # Configuración
            threshold = self.comparator.similarity_threshold
            ignore_cover = self.comparator.ignore_first_page
            
            self.log_message("🔍 COMPARACIÓN MEJORADA INICIADA")
            self.log_message("=" * 80)
            self.log_message(f"⏰ Inicio: {datetime.now().strftime('%H:%M:%S')}")
            self.log_message(f"📄 PDFs a verificar: {len(self.selected_pdfs)}")
            self.log_message(f"📁 Carpeta de búsqueda: {self.search_folder}")
            self.log_message(f"🎯 Umbral de similitud: {threshold:.2f}")
            self.log_message(f"📑 Ignorar portadas: {'SÍ' if ignore_cover else 'NO'}")
            self.log_message("=" * 80)
            
            # Encontrar todos los PDFs en la carpeta de búsqueda
            all_pdf_files = list(search_path.rglob("*.pdf"))
            total_search_files = len(all_pdf_files)
            
            self.log_message(f"📋 PDFs encontrados en carpeta: {total_search_files}")
            
            if total_search_files == 0:
                self.log_message("❌ No se encontraron archivos PDF en la carpeta de búsqueda")
                return
            
            # Verificación rápida de PDFs
            self.log_message("\n🔍 Verificando PDFs...")
            valid_search_pdfs = []
            
            for pdf_file in all_pdf_files:
                is_valid, message = self.comparator.is_valid_pdf(pdf_file)
                if is_valid:
                    valid_search_pdfs.append(pdf_file)
            
            self.log_message(f"✅ PDFs válidos para comparar: {len(valid_search_pdfs)}")
            
            # Comparación mejorada
            self.log_message("\n🔍 Iniciando comparación mejorada...")
            
            duplicate_results = {}
            total_comparisons = len(self.selected_pdfs) * len(valid_search_pdfs)
            current_comparison = 0
            
            for selected_pdf in self.selected_pdfs:
                if not self.is_running:
                    return
                    
                selected_name = Path(selected_pdf).name
                duplicate_results[selected_pdf] = []
                
                self.log_message(f"\n📋 Analizando: {selected_name}")
                
                for search_pdf in valid_search_pdfs:
                    if not self.is_running:
                        return
                    
                    # No comparar el mismo archivo
                    if selected_pdf == str(search_pdf):
                        continue
                    
                    current_comparison += 1
                    if current_comparison % 10 == 0:
                        self.update_progress(current_comparison, total_comparisons, 
                                           f"Comparando: {selected_name}")
                    
                    try:
                        is_similar, similarity, details = self.comparator.compare_pdfs_optimized(
                            selected_pdf, str(search_pdf))
                        
                        if is_similar:
                            duplicate_results[selected_pdf].append({
                                'file': str(search_pdf),
                                'similarity': similarity,
                                'details': details
                            })
                            self.log_message(f"   🎯 DUPLICADO DETECTADO: {search_pdf.name} ({similarity:.1%})")
                            self.log_message(f"      📝 {details}")
                        
                    except Exception as e:
                        # Continuar con la siguiente comparación si hay error
                        continue
            
            # Mostrar resultados
            self.log_message("\n" + "=" * 80)
            self.log_message("📊 RESULTADOS FINALES")
            self.log_message("=" * 80)
            
            pdfs_with_duplicates = 0
            total_duplicates_found = 0
            
            for selected_pdf, duplicates in duplicate_results.items():
                if duplicates:
                    pdfs_with_duplicates += 1
                    total_duplicates_found += len(duplicates)
                    
                    selected_name = Path(selected_pdf).name
                    self.log_message(f"\n🚨 DUPLICADOS ENCONTRADOS PARA: {selected_name}")
                    self.log_message("─" * 60)
                    
                    for dup in sorted(duplicates, key=lambda x: x['similarity'], reverse=True):
                        dup_name = Path(dup['file']).name
                        self.log_message(f"   📄 {dup_name}")
                        self.log_message(f"      📍 {dup['file']}")
                        self.log_message(f"      📊 Similitud: {dup['similarity']:.1%}")
                        self.log_message(f"      📝 {dup.get('details', '')}")
            
            if pdfs_with_duplicates == 0:
                self.log_message("✅ No se encontraron documentos similares")
                self.log_message("   💡 Sugerencia: Prueba con un umbral más bajo (0.65)")
            else:
                self.log_message(f"\n📈 ESTADÍSTICAS:")
                self.log_message(f"   • PDFs con documentos similares: {pdfs_with_duplicates}")
                self.log_message(f"   • Total de similares encontrados: {total_duplicates_found}")
                self.log_message(f"   • Umbral utilizado: {threshold:.2f}")
                self.log_message(f"   • Portadas ignoradas: {'SÍ' if ignore_cover else 'NO'}")
            
        except Exception as e:
            self.log_message(f"❌ ERROR: {str(e)}")
        finally:
            self.root.after(0, self.comparison_finished)
    
    def comparison_finished(self):
        self.progress['value'] = 100
        self.compare_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        self.status_label.config(text="Comparación completada")
        self.log_message("\n✅ COMPARACIÓN COMPLETADA")
        self.is_running = False

if __name__ == "__main__":
    try:
        import fitz
    except ImportError:
        print("❌ Error: Se requiere PyMuPDF. Instala con: pip install PyMuPDF")
        exit(1)
    
    root = tk.Tk()
    app = PDFComparatorGUI(root)
    root.mainloop()