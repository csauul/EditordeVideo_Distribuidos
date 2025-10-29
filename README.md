[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/1MGzzKHf)
# IVFX
Currently, you have some initial files at your disposal for implementing the IVFX project.

- A `Makefile` that instructs you on how to execute each element of the system.
- A Slice file named `ivfx.ice`, where interfaces have been specified.
- The scripts for the implementation of servers and clients with part of the functionality: `Client.py`, `ProcessingManager.py`, and `VPFactory.py`.
- A `videos/` directory with some video files that you can use to test the system.
- A config file named `app.config` to specify the configuration of the system.

The functionality provided in this skeleton is based on the following file/directory structure:

- `Client.py` takes the video from the `videos/` directory.
- *ProcessingManager* objects save their files in a `manager_data/<client_id>` directory, where `<client_id>` is the ID provided by the adapter when the *Assembler* is added.
- *VideoProcessor* objects save their files in a `processor_data/<video_processor_id>` directory, where `<video_processor_id>` is the ID provided by the adapter.
- The original video is saved as `original_video` in the corresponding directory by the *ProcessingManager*.
- Original file fragments are saved as `o_fragment_<fragment_index>`.
- Processed file fragments are saved as `p_fragment_<fragment_index>`.
- The video downloaded from the server is saved as `final_video.mp4` in a `downloads/` directory.

Develop the app according to the specification, and remember that **you cannot modify `ivfx.ice`**.

## Dependencies
You need to install ffmpeg to run the project:

```bash
sudo apt install ffmpeg
pip install ffmpeg-python
```
