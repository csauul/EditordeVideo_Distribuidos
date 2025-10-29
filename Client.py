#!/usr/bin/python3
import sys
import os
import Ice
import IceStorm
Ice.loadSlice('-I {} ivfx.ice'.format(Ice.getSliceDir()))
import IVFX
import uuid
import subprocess

VIDEOS_DIR = 'downloads/'
CHUNK_SIZE = 1024 * 1024


class Assembler(IVFX.Assembler):
    def __init__(self, clientId):
        self.clientId = clientId
        self.fragments = {}
        self.total_fragments = None  # se puede establecer desde fuera
        
        os.makedirs(VIDEOS_DIR, exist_ok=True)
    
    def fragmentReady(self, index, vprocessor_proxy, clientId, current=None):
        print(f"[Assembler] Fragmento {index} listo del cliente {clientId}")
        if(clientId == self.clientId):
            fragment_data = vprocessor_proxy.download(index) # Llama al método download del VideoProcessor para obtener el fragmento
            self.fragments[index] = fragment_data
            # Si ya tenemos todos los fragmentos, ensamblamos
            if self.total_fragments and len(self.fragments) == self.total_fragments:
                print("[Assembler] Todos los fragmentos recibidos. Ensamblando vídeo final...")
                # 1. Guardar los fragmentos en archivos individuales
                fragment_paths = []
                os.makedirs("downloads/temp_fragments", exist_ok=True)
                for i in range(self.total_fragments):
                    frag_path = os.path.abspath(f"downloads/temp_fragments/fragment_{i}.mp4")
                    with open(frag_path, "wb") as f:
                        f.write(self.fragments[i])
                    fragment_paths.append(frag_path)
                # 2. Crear archivo list.txt para ffmpeg
                list_path = os.path.abspath("downloads/temp_fragments/list.txt")
                with open(list_path, "w") as f:
                    for frag in fragment_paths:
                        f.write(f"file '{frag}'\n")
                
                # 3. Ensamblar con ffmpeg usando concat
                output_path = os.path.join("downloads", f"{self.clientId}_final.mp4")
                try:
                    subprocess.run([
                        "ffmpeg", "-f", "concat", "-safe", "0", "-i", list_path,
                        "-c", "copy", "-loglevel", "quiet", output_path
                    ], check=True)
                    print(f"[Assembler] Vídeo final ensamblado en {output_path}")
                except subprocess.CalledProcessError as e:
                    print(f"[Assembler] Error al ensamblar vídeo con ffmpeg: {e}")
                
                current.adapter.getCommunicator().shutdown()
                
            
            
        else:
            print(f"[Assembler] Fragmento {index} recibido de un cliente diferente: {clientId}. Ignorando...")

class Client(Ice.Application):
    def run(self, argv):
        
        
        video_path = argv[2]
        n_fragments = int(argv[3])
        self.client_id = str(uuid.uuid4())  

        ic = self.communicator()

        # Obtener proxy al ProcessingManager
        manager_proxy = ic.stringToProxy("manager -t -e 1.1 @ PManagerAdapter")
        self.manager = IVFX.ProcessingManagerPrx.checkedCast(manager_proxy)

        # Configurar adaptador y Assembler
        adapter = ic.createObjectAdapter("ClientAdapter")
        assembler_servant = Assembler(self.client_id)
        assembler_servant.total_fragments = n_fragments
        subscriber = adapter.addWithUUID(assembler_servant)
        identity= subscriber.ice_getIdentity()
        proxy_direct=adapter.createDirectProxy(identity)
        print(f"Objeto suscriptor creado con UUID: {subscriber}")
        

        # Conectar a IceStorm
        key='IceStorm.TopicManager.Proxy'
        proxy=ic.propertyToProxy(key)
        if proxy is None:
            print(f"Error: No se pudo obtener el proxy para {key}", flush=True)
            return 1
        print("Using IceStorm in: '%s'" % proxy)
        topic_mgr = IceStorm.TopicManagerPrx.checkedCast(proxy)
        if not topic_mgr:
            print(f"Proxy invalido", flush=True)
            return 1
        print("IceStorm TopicManager conectado correctamente en: '%s "% proxy, flush=True)
        topic_name = "ProcessingUpdates"
        try:
            topic= topic_mgr.create(topic_name)
        except IceStorm.TopicExists:
            topic = topic_mgr.retrieve(topic_name)

        try:
            topic.subscribeAndGetPublisher({},proxy_direct)
        except IceStorm.TopicNotFound:
            print(f"Suscripcion no exitosa", flush=True)
            return 1
        print(f"Suscrito al topic '{topic_name}' con el UUID: {subscriber}")
        print(f"Cliente con id: {self.client_id}")
        adapter.activate()
        # Subir vídeo
        print("[Cliente] Subiendo vídeo...")
        self.upload_video(video_path)

        # Lanzar procesamiento
        print("[Cliente] Solicitando procesamiento...")
        self.manager.process(self.client_id, n_fragments)

        
        self.shutdownOnInterrupt()
        ic.waitForShutdown()
        print(f"DesSuscrito del topic '{topic_name}' con el UUID: {subscriber}")
        topic.unsubscribe(subscriber)
        self.manager.cleanup(self.client_id)
        return 0

    def upload_video(self, file_path):
        f = open(file_path, 'rb')
        while True:
            chunk = f.read(CHUNK_SIZE)
            self.manager.upload(self.client_id, chunk)
            if len(chunk) < CHUNK_SIZE:
                break

        f.close()


if __name__ == '__main__':
    app = Client()
    exit_status = app.main(sys.argv)
    sys.exit(exit_status)
