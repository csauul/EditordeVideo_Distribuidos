#include <Ice/BuiltinSequences.ice>

module IVFX {  // IceVideoFX System

  exception FileNotReadyError {
    string reason;
  };

  interface ProcessingManager {
    void upload(string clientId, Ice::ByteSeq data);
    void process(string clientId, int nFragments) throws FileNotReadyError;
    void cleanup(string clientId);
  };

  interface VideoProcessor {
    void upload(Ice::ByteSeq data);
    void gblur() throws FileNotReadyError;
    Ice::ByteSeq download(int chunk) throws FileNotReadyError;
    void destroy();
  };

  interface VPFactory {
    VideoProcessor* create(int index, string clientId);
  };

  interface Assembler {
    void fragmentReady(
      int index,
      VideoProcessor* vprocessor,
      string clientId
    );
  };

};
