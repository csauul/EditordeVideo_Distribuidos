#!/usr/bin/python3
import ffmpeg
import sys 
import os 
import IceStorm
import Ice
Ice.loadSlice('-I {} ivfx.ice'.format(Ice.getSliceDir()))
import IVFX
import shutil

VIDEOS_DIR = 'processor_data/'

class VideoProcessorI(IVFX.VideoProcessor):
    def __init__(self, index, clientId,processing_updates_publisher):
        self.index = index
        self.clientId = clientId
        self.processing_updates_publisher = processing_updates_publisher
        self.file_name = f"video_processor_{index}_client_{clientId}.mp4"
        self.file_path = os.path.join(f'{VIDEOS_DIR}{clientId}', self.file_name)
        self.output_path = self.file_path +".tmp.mp4"

    def gblur(self, current=None):  
            try:
                (
                ffmpeg
                .input(self.file_path)
                .filter('gblur', sigma=30)
                .output(self.output_path)
                .global_args('-loglevel', 'error')
                .run()
                )
                os.replace(self.output_path, self.file_path)
            except ffmpeg.Error as e:
                print("Error ejecutando ffmpeg:")
                print("STDOUT:", e.stdout.decode('utf-8') if e.stdout else "")
                print("STDERR:", e.stderr.decode('utf-8') if e.stderr else "")
                raise
            
            print(f'VideoProcessor {self.index}: gblur finished', flush=True)
            proxy = IVFX.VideoProcessorPrx.uncheckedCast(current.adapter.createProxy(current.id))
            print(f"[DEBUG] Enviando fragmentReady con index={self.index}, cliente={self.clientId}", flush=True)
            self.processing_updates_publisher.fragmentReady(self.index, proxy, self.clientId)
            print(f"[DEBUG] fragmentReady enviado con index={self.index}, cliente={self.clientId}", flush=True)
    
    def upload(self, data, current=None):
        try:
            client_dir= os.path.join(VIDEOS_DIR, self.clientId)
            os.makedirs(client_dir, exist_ok=True)

            with open(self.file_path, "wb") as f:
                f.write(data)

            print(f"[VP {self.index}] Fragmento recibido correctamente", flush=True)
        except Exception as e:
            print(f"[VP {self.index}] Error en upload: {e}", flush=True)
            raise

    def destroy(self, current):
        try:
            #Eliminar archivos
            dir=os.path.join(VIDEOS_DIR, self.clientId)
            if os.path.exists(dir):
                shutil.rmtree(dir)

            # Destruir VideoProcesor
            if current is not None:
                current.adapter.remove(current.id)
            print(f"VideoProcessor {self.index} de cliente {self.clientId} destruido.", flush=True)
        except Exception as e:
            print(f"[VP {self.index}] Error en destroy: {e}", flush=True)
    
    def download(self, chunk, current=None):
        try:
            with open(self.file_path, "rb") as f:
                return f.read()
        except Exception as e:
            print(f"[VP {self.index}] Error en download: {e}", flush=True)
            raise IVFX.FileNotReadyError(reason=f"No se pudo descargar el fragmento {chunk}: {str(e)}")



class VPFactoryI(IVFX.VPFactory):
    def __init__(self,topic):
        self.videoprocessors = []#lista para evitar GC
        self.topic= topic

    def create(self, index, clientId, current=None):
        num_subs = self.topic.getSubscribers()
        print(f"Suscriptores: {len(num_subs)}")
        publisher=self.topic.getPublisher()
        self.processing_updates_publisher = IVFX.AssemblerPrx.uncheckedCast(publisher)
        servant = VideoProcessorI(index, clientId,self.processing_updates_publisher)
        proxy = current.adapter.addWithUUID(servant)
        self.videoprocessors.append(servant)
        print(f"[VPFactory] VideoProcessor creado: cliente={clientId}, fragmento={index}", flush=True)
        self.videoproxy= IVFX.VideoProcessorPrx.uncheckedCast(proxy)
        return self.videoproxy

class Server(Ice.Application):
   def run(self, argv):
        # Crear el comunicador de Ice
        ic = self.communicator()
        
        # Crear el adaptador y el topic
        adapter = ic.createObjectAdapter("VPFactoryAdapter")
        key='IceStorm.TopicManager.Proxy'
        proxy=ic.propertyToProxy(key)
        if proxy is None:
            print(f"Error: No se pudo obtener el proxy para {key}", flush=True)
            return None
        print("IceStorm TopicManager en: '%s "% proxy, flush=True)
        topic_mgr = IceStorm.TopicManagerPrx.checkedCast(proxy)
        if not topic_mgr:
            print(f"Error: No se pudo obtener el TopicManager", flush=True)
            return 2
        print("Se ha conectado correctamente al TopicManager de IceStorm", flush=True)
        topic_name= "ProcessingUpdates"
        try:
            topic= topic_mgr.create(topic_name)
        except IceStorm.TopicExists:
            topic = topic_mgr.retrieve(topic_name)

        # Crear el objeto VPFactory que gestionará la creación de VideoProcessor
        vp_factory = VPFactoryI(topic)

        # Añadir el objeto VPFactory al servidor de Ice
        proxy = adapter.add(vp_factory, ic.stringToIdentity("VPFactory"))
        
        # Imprimir el proxy para referencia
        print(f"Servidor de VPFactory iniciado con proxy: {proxy}", flush=True)

        # Activar el adaptador
        adapter.activate()
        self.shutdownOnInterrupt()
        ic.waitForShutdown()

        return 0   

if __name__ == '__main__':
    app = Server()
    exit_status = app.main(sys.argv)
    sys.exit(exit_status)