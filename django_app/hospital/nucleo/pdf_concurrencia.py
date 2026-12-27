import threading

from hospital.carga_diferida import Diferido

pisa = Diferido("xhtml2pdf.pisa")
# aqui solo maximo dos pdf al mismo tiempo pq la libreria de pdf tranca los hilos del servidor si varios generan constancias ademas en base a los pdf q este sistema importa y registra se hacen rapido
SEMAFORO_PDF = threading.Semaphore(2)


def generar_pdf_controlado(html, dest, **kwargs):
    with SEMAFORO_PDF:
        return pisa.CreatePDF(html, dest=dest, **kwargs)
