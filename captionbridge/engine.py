from pathlib import Path
import shutil
import subprocess
import tempfile
from .project import POSITIONS

def render(project, output, cancel=None, progress=None, *, crf=18, preset="medium", resolution=0, audio="aac", encoder="libx264"):
    if crf not in (15,18,23,28) or preset not in ("fast","medium","slow") or resolution not in (0,480,720,1080,2160) or audio not in ("aac","copy","none") or encoder not in ("libx264","libx265"):
        raise ValueError("Invalid render settings")
    project.validate()
    source = Path(project.source).resolve()
    output = Path(output).resolve()
    if output == source or output.exists() or output.suffix.lower() != ".mp4":
        raise ValueError("Select a new MP4 output file")
    with tempfile.TemporaryDirectory(prefix="captionbridge-") as directory:
        work = Path(directory)
        filters = []
        inputs=[]
        previous="0:v:0"
        for i, overlay in enumerate(project.overlays):
            enable=f"enable=\'gte(t,{overlay.start_ms/1000})*lt(t,{overlay.end_ms/1000})\'"
            output_label=f"v{i}"
            if overlay.kind=="Blur":
                x=min(overlay.x,overlay.x2); y=min(overlay.y,overlay.y2)
                w=max(2,int(abs(overlay.x-overlay.x2)*project.width)//2*2)
                h=max(2,int(abs(overlay.y-overlay.y2)*project.height)//2*2)
                px=min(project.width-w,int(x*project.width)//2*2); py=min(project.height-h,int(y*project.height)//2*2)
                radius=min(overlay.thickness,max(0,min(w,h)//2-1))
                filters.extend([f"[{previous}]split[base{i}][crop{i}]",f"[crop{i}]crop={w}:{h}:{px}:{py}:exact=1,boxblur={radius}:1:cr=0[blur{i}]",f"[base{i}][blur{i}]overlay={px}:{py}:{enable}[{output_label}]"])
                previous=output_label
                continue
            if overlay.kind!="Text":
                from .shapes import save_shape
                filename=f"shape{i}.png"
                save_shape(overlay,project.width,project.height,work/filename)
                inputs.extend(["-i",filename])
                index=len(inputs)//2
                filters.append(f"[{previous}][{index}:v]overlay=0:0:eof_action=repeat:{enable}[{output_label}]")
                previous=output_label
                continue
            (work / f"text{i}.txt").write_text(overlay.text, encoding="utf-8")
            shutil.copyfile(overlay.font, work / f"font{i}.ttf")
            x,y=(f"(w-tw)*{overlay.x}",f"(h-th)*{overlay.y}") if overlay.position=="Custom" else POSITIONS[overlay.position]
            filters.append(f"[{previous}]drawtext=textfile=text{i}.txt:fontfile=font{i}.ttf:expansion=none:fontsize={overlay.size}:fontcolor=0x{overlay.colour[1:]}:x={x}:y={y}:borderw={overlay.outline}:bordercolor=black:box={int(overlay.background)}:boxcolor=black@0.5:boxborderw=10:{enable}[{output_label}]")
            previous=output_label
        cmd = ["ffmpeg", "-nostdin", "-n", "-v", "error", "-progress", "pipe:1", "-i", str(source), *inputs]
        if resolution:
            filters.append(f"[{previous}]scale=-2:{resolution}[scaled]")
            previous="scaled"
        if filters:
            cmd += ["-filter_complex_threads","1","-filter_complex",";".join(filters),"-map",f"[{previous}]"]
        else:
            cmd += ["-map","0:v:0"]
        cmd += ["-map","0:a?"]
        cmd += ["-c:v",encoder,"-crf",str(crf),"-preset",preset,"-pix_fmt","yuv420p"]
        cmd += ["-an"] if audio=="none" else ["-c:a",audio]+(["-b:a","192k"] if audio=="aac" else [])
        cmd += ["-movflags","+faststart"]
        # Reserve a private temporary output on the destination filesystem.
        with tempfile.TemporaryDirectory(prefix=".captionbridge-", dir=output.parent) as outdir:
            candidate = Path(outdir) / "render.mp4"
            cmd.append(str(candidate))
            with (work / "errors.log").open("w+") as errors:
                process = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE, stderr=errors, text=True)
                import threading
                stopped = threading.Event()
                def watch():
                    while not stopped.wait(0.1):
                        if cancel is not None and cancel.is_set():
                            if process.poll() is None:
                                process.kill()
                            return
                watcher = threading.Thread(target=watch, daemon=True)
                watcher.start()
                try:
                    for line in process.stdout:
                        if progress and line.startswith("out_time_us="):
                            try:
                                progress(min(99, max(0, int(int(line.split("=")[1]) / (project.duration_ms * 10)))))
                            except ValueError:
                                pass
                    code = process.wait()
                finally:
                    if process.poll() is None:
                        process.kill()
                        process.wait()
                    stopped.set()
                    watcher.join()
                    process.stdout.close()
                if cancel is not None and cancel.is_set():
                    raise RuntimeError("Rendering cancelled")
                if code:
                    errors.seek(0)
                    raise RuntimeError(errors.read()[-4000:] or "FFmpeg failed")
            subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", str(candidate)], check=True, capture_output=True)
            if not candidate.stat().st_size:
                raise RuntimeError("Empty output")
            # Atomic publication without replacing any existing destination.
            import os
            os.link(candidate, output)
            if progress:
                progress(100)
    return output
