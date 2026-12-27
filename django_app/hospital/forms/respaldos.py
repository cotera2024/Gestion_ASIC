import os

from django import forms

from hospital.nucleo.json_rapido import JSONDecodeError, de_json


class UploadJSONForm(forms.Form):
    file = forms.FileField(label="Subir JSON de autorización")

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if not uploaded:
            raise forms.ValidationError("Debe seleccionar un archivo.")
        if uploaded.size > 2 * 1024 * 1024:
            raise forms.ValidationError("El archivo no debe exceder 2 MB.")
        ext = os.path.splitext(uploaded.name)[1].lower()
        if ext != '.json':
            raise forms.ValidationError("El archivo debe tener extensión .json.")
        try:
            data = de_json(uploaded.read())
            uploaded.seek(0)
            if not isinstance(data, (dict, list)):
                raise forms.ValidationError("El archivo JSON no tiene una estructura de datos válida.")
        except JSONDecodeError:
            raise forms.ValidationError("El archivo no contiene un JSON sintácticamente válido.")
        except Exception:
            raise forms.ValidationError("Error al procesar el archivo JSON.")
        return uploaded
