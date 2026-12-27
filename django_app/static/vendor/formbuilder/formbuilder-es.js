// Traducción completa para jQuery FormBuilder al español
document.addEventListener("DOMContentLoaded", function () {
  // Esperar un poco a que el FormBuilder cargue
  setTimeout(() => {
    const reemplazos = {
      "Add a field": "Agregar campo",
      "Field Label": "Etiqueta del campo",
      "Field Type": "Tipo de campo",
      "Required": "Obligatorio",
      "Placeholder": "Marcador de posición",
      "Help Text": "Texto de ayuda",
      "Options": "Opciones",
      "Value": "Valor",
      "Name": "Nombre",
      "Rows": "Filas",
      "Min": "Mínimo",
      "Max": "Máximo",
      "Step": "Paso",
      "Default Value": "Valor por defecto",
      "Text Field": "Campo de texto",
      "Text Area": "Área de texto",
      "Number": "Número",
      "Date Field": "Campo de fecha",
      "Select": "Lista desplegable",
      "Checkbox Group": "Casilla de verificación",
      "Radio Group": "Grupo de opciones",
      "Email": "Correo electrónico",
      "File Upload": "Subir archivo",
      "Header": "Encabezado",
      "Paragraph": "Párrafo",
      "Hidden": "Oculto",
      "Button": "Botón",
      "Access": "Acceso",
      "Limit access to one or more of the following roles:": "Limitar acceso a uno o más roles:",
      "Close": "Cerrar",
      "Save": "Guardar",
      "Edit": "Editar",
      "Remove": "Eliminar",
      "Add Option": "Agregar opción",
      "Select All": "Seleccionar todo",
      "Clear All": "Limpiar todo",
      "Drag and drop a field from the right to this area":
        "Arrastra y suelta un campo desde la derecha hasta esta área",
      "No fields added yet": "Aún no se han agregado campos",
    };

    // Recorre el DOM y reemplaza texto en todos los nodos visibles
    const reemplazarTexto = (nodo) => {
      if (nodo.nodeType === 3) {
        let texto = nodo.nodeValue;
        for (let [en, es] of Object.entries(reemplazos)) {
          const regex = new RegExp("\\b" + en + "\\b", "gi");
          texto = texto.replace(regex, es);
        }
        nodo.nodeValue = texto;
      } else if (nodo.nodeType === 1 && nodo.childNodes.length > 0) {
        nodo.childNodes.forEach(reemplazarTexto);
      }
    };

    reemplazarTexto(document.body);
  }, 1500); // Espera 1.5 segundos después de cargar el FormBuilder
});

