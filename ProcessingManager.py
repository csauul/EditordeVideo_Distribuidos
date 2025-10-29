#!/usr/bin/python3
import ffmpeg
import sys
import os
from concurrent.futures import ThreadPoolExecutor
import Ice
Ice.loadSlice('-I {} ivfx.ice'.format(Ice.getSliceDir()))
import IVFX
import shutil

VIDEOS_DIR = 'manager_data/'
CHUNK_SIZE = 32 * 1024

class ProcessingManagerI(IVFX.ProcessingManager): 
    def __init__(self, vpfactory):
        self.vpfactory = vpfactory
        self.client_vprocessors = {}
        os.makedirs(VIDEOS_DIR, exist_ok=True)

    def upload(self, client_id, data, current=None ):
        client_dir= os.path.join(VIDEOS_DIR, client_id)
        os.makedirs(client_dir, exist_ok=True)

        file_path= os.path.join(client_dir, 'original_video.mp4')

        # Abrir para acumular
        with open(file_path, 'ab') as f:
            f.write(data)

    def process(self, clientId, nFragments, current=None):
        """
        Divide el vídeo del cliente en fragmentos, crea VideoProcessors,
        les envía su fragmento y lanza el procesamiento (gblur).
        """
        print(f'Manager: {clientId} - Starting processing...', flush=True)
        
        self.prepare_video_fragments(clientId, nFragments)
        
        for i in range(nFragments):
            try: 
                #Creamos el videoprocessor remoto para el fragmento
                videoprocessor = self.vpfactory.create(i , clientId)
                
                #Guardamos el proxy
                if clientId not in self.client_vprocessors:
                    self.client_vprocessors[clientId] = []
                    
                self.client_vprocessors[clientId].append(videoprocessor)
                    
                # Lee el fragmento correspondiente
                fragment_path = os.path.join(VIDEOS_DIR, clientId, f'o_fragment_{i}.mp4')
                with open(fragment_path, 'rb') as frag_file:
                    data = frag_file.read()
                
                # Envía el fragmento al VideoProcessor
                videoprocessor.upload(data)
                # Lanza el procesamiento con el filtro gblur
                print(f'Manager: {clientId} - Fragmento {i} enviado para procesar', flush=True)
                videoprocessor.gblur()
            except Exception as e:
                print(f"[Error] Fragmento {i} - {e}", flush=True)
        
        print(f'Manager: {clientId} - Todos los fragmentos fueron enviados', flush=True)

    def prepare_video_fragments(self, client_id, n_fragments):
        """
        Usa ffmpeg para dividir el vídeo original del cliente en N partes iguales.
        Se ejecuta en paralelo para mayor rapidez.
        """
        def gen_video_fragment(start_time, segment_duration, input_file, output_file):
            ffmpeg.input(input_file, ss=start_time, t=segment_duration)\
                .output(output_file)\
                .global_args('-loglevel', 'quiet')\
                .run()

        # Analiza el vídeo para obtener la duración total
        probe = ffmpeg.probe(f'{VIDEOS_DIR}{client_id}/original_video.mp4')
        duration = float(probe['format']['duration'])
        print(f"[Fragmentación] Cliente {client_id}: duración del vídeo original: {duration} segundos.", flush=True)

        # Calcula duración de cada fragmento
        segment_duration = duration / n_fragments

        input_file = f'{VIDEOS_DIR}{client_id}/original_video.mp4'

        fragment_tasks = [  # Crea las tareas de fragmentación
            (i * segment_duration, segment_duration, input_file,
             f'{VIDEOS_DIR}{client_id}/o_fragment_{i}.mp4')
            for i in range(n_fragments)
        ]

        with ThreadPoolExecutor() as executor:
            futures = [executor.submit(gen_video_fragment, *args) for args in fragment_tasks]

            for future in futures:
                future.result() # Espera que cada fragmento termine
        
        print(f"[Fragmentación] Cliente {client_id}: vídeo dividido en {n_fragments} fragmentos.", flush=True)

    def cleanup(self, client_id, current=None):
        """
        Elimina todos los archivos temporales del cliente.
        Se llama desde el cliente cuando ya no necesite los datos.
        """
        print(f"[Cleanup] Iniciando limpieza para cliente: {client_id}", flush=True)
        directorios_cliente = [
        os.path.join("manager_data", client_id),
        os.path.join("downloads", "temp_fragments"),
        os.path.join("processor_data", client_id),
        ]

        #Funcion de borrado 
        for path in directorios_cliente:
            if os.path.exists(path):
                try:
                    shutil.rmtree(path)
                    print(f"[Cleanup] Directorio eliminado: {path}", flush=True)
                except Exception as e:
                    print(f"[Cleanup] Error al eliminar el directorio {path}: {e}", flush=True)
            else:
                print(f"[Cleanup] Directorio no encontrado (omitido): {path}", flush=True)
            
        VPprocessors=self.client_vprocessors.get(client_id, [])
        for vp in VPprocessors:
            try:
                vp.destroy()  # Llama al método destroy del VideoProcessor
                print(f"[Cleanup] VideoProcessor destruido para cliente {client_id}.", flush=True)
            except Exception as e:
                print(f"[Cleanup] Error al destruir VideoProcessor: {e}", flush=True)

        print(f"[Cleanup] Cliente {client_id}: datos temporales eliminados.", flush=True)

class Server(Ice.Application):
    def run(self, args):
        #Creamos el broker/comunicador
        ic = self.communicator()

        vpfactory_proxy = ic.stringToProxy("VPFactory -t -e 1.1 @ VPFactoryAdapter")
        vpfactory = IVFX.VPFactoryPrx.checkedCast(vpfactory_proxy)
        if not vpfactory:
            print("VPFactory no está registrado correctamente.")
        else:
            print("VPFactory registrado y accesible.")

        manager_adapter = ic.createObjectAdapter("PManagerAdapter")
        pManager = ProcessingManagerI(vpfactory)
        manager_proxy = manager_adapter.add(pManager, ic.stringToIdentity("manager"))
        manager_adapter.activate()

        print(f"Servidor iniciado en: {manager_proxy}")
        
        self.shutdownOnInterrupt()
        ic.waitForShutdown()
        return 0
    

if __name__ == '__main__':
    app = Server()
    exit_status = app.main(sys.argv)
    sys.exit(exit_status)