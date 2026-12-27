// Traducción avanzada y segura para FormBuilder (evita romper modales)
(function () {
  function onReady(fn) {
    if (document.readyState === 'loading')
      document.addEventListener('DOMContentLoaded', fn);
    else fn();
  }

  onReady(function () {
    function waitForFormBuilder(cb) {
      if (window.jQuery && jQuery.fn && jQuery.fn.formBuilder) return cb();
      setTimeout(() => waitForFormBuilder(cb), 300);
    }

    waitForFormBuilder(function () {
      const MAP = {
        "Label": "Etiqueta",
        "Required": "Requerido",
        "Text Field": "Campo de texto",
        "Number": "Número",
        "Date Field": "Campo de fecha",
        "File Upload": "Subir archivo",
        "Select": "Lista desplegable",
        "Checkbox Group": "Casillas de verificación",
        "Radio Group": "Grupo de opciones",
        "Button": "Botón",
        "Help Text": "Texto de ayuda",
        "Placeholder": "Marcador de posición",
        "Class": "Clase CSS",
        "Name": "Nombre del campo",
        "Access": "Acceso",
        "Limit access to one or more of the following roles:": "Limita el acceso a uno o más de los siguientes roles:",
        "Value": "Valor",
        "Type": "Tipo",
        "Options": "Opciones",
        "Add Option +": "Agregar opción +",
        "Option 1": "Opción 1",
        "Option 2": "Opción 2",
        "Option 3": "Opción 3",
        "Enable Other": "Habilitar 'Otro'",
        'Enable "Other"': 'Habilitar "Otro"',
        "Allow users to enter an unlisted option": "Permitir opción no listada",
        "Inline": "En línea",
        "Show radio inline": "Mostrar opciones en línea",
        "Multiple Files": "Múltiples archivos",
        "Allow users to upload multiple files": "Permitir subir múltiples archivos",
        "Max Length": "Longitud máxima",
        "Min": "Mínimo",
        "Max": "Máximo",
        "Step": "Paso",
        "Close": "Cerrar",
        "Paragraph": "Párrafo",
        "Header": "Encabezado",
        "Autocomplete": "Autocompletar",
        "Hidden": "Campo oculto",
        "Text Area": "Área de texto",
        "Content": "Contenido",
        "Only accept a predefined Option": "Aceptar solo una opción predefinida",
        "Default": "Predeterminado",
        "Danger": "Peligro",
        "Info": "Información",
        "Primary": "Principal",
        "Success": "Éxito",
        "Warning": "Advertencia",
        "Add option +": "Agregar opción +",
        "Add option": "Agregar opción",
      };

      // Evita modificar inputs o selects directamente
      function translateNodeText(node) {
        if (!node) return;
        if (node.nodeType === 3) {
          const text = node.nodeValue.trim();
          if (!text) return;
          Object.keys(MAP).forEach(k => {
            const re = new RegExp(`\\b${k}\\b`, 'gi');
            if (re.test(node.nodeValue)) {
              node.nodeValue = node.nodeValue.replace(re, MAP[k]);
            }
          });
        } else if (node.nodeType === 1) {
          if (['INPUT', 'TEXTAREA', 'SELECT'].includes(node.tagName)) return;
          if (node.childNodes.length === 1 && node.childNodes[0].nodeType === 3) {
            const txt = node.textContent.trim();
            Object.keys(MAP).forEach(k => {
              const re = new RegExp(`\\b${k}\\b`, 'gi');
              if (re.test(txt)) node.textContent = txt.replace(re, MAP[k]);
            });
          }
        }
      }

      function translateTree(root) {
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, null, false);
        let node = walker.currentNode;
        while (node) {
          translateNodeText(node);
          node = walker.nextNode();
        }
      }

      let timeout;
      const observer = new MutationObserver(() => {
        clearTimeout(timeout);
        timeout = setTimeout(() => translateTree(document.body), 400);
      });

      observer.observe(document.body, { childList: true, subtree: true, characterData: true });
      setTimeout(() => translateTree(document.body), 1000);
    });
  });
})();

