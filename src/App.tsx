/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HardDrive, Pause, Play, Plus, RotateCcw, Square, Trash2, Upload, X } from 'lucide-react';
import * as THREE from 'three';

type SceneFormat = 'ply' | 'splat';

interface Keyframe {
  position: THREE.Vector3;
  target: THREE.Vector3;
  id: number;
}

interface Status {
  type: 'idle' | 'loading' | 'success' | 'error';
  message: string;
}

interface ModelInfo {
  name: string;
  format: SceneFormat;
  sizeLabel: string;
  source: 'local' | 'remote';
}

type CameraReadout = {
  pos: Record<'x' | 'y' | 'z', number>;
  target: Record<'x' | 'y' | 'z', number>;
};

type ViewerControls = {
  enabled?: boolean;
  target?: THREE.Vector3;
  update?: () => void;
  rotateSpeed?: number;
  zoomSpeed?: number;
};

type SplatViewer = {
  camera?: THREE.PerspectiveCamera;
  controls?: ViewerControls;
  orbitControls?: ViewerControls;
  cameraControls?: ViewerControls;
  init: () => void;
  start: () => void;
  dispose: () => Promise<void> | void;
  addSplatScene: (
    url: string,
    options: { format: unknown; splatAlphaCrop: number; showLoadingUI: boolean },
  ) => Promise<void>;
};

type GaussianSplatsModule = {
  Viewer: new (options: Record<string, unknown>) => SplatViewer;
  SceneFormat: { Ply: unknown; Splat: unknown };
};

const AXES = ['X', 'Y', 'Z'] as const;
const DEMO_SCENE_URL = 'https://huggingface.co/cakewalk/splat-data/resolve/main/train.splat';
const EMPTY_READOUT: CameraReadout = {
  pos: { x: 0, y: 0, z: 0 },
  target: { x: 0, y: 0, z: 0 },
};

let gaussianSplatsModulePromise: Promise<GaussianSplatsModule> | null = null;

function loadGaussianSplatsModule() {
  gaussianSplatsModulePromise ??= import('@mkkellogg/gaussian-splats-3d') as Promise<GaussianSplatsModule>;
  return gaussianSplatsModulePromise;
}

function vecToReadout(v: THREE.Vector3) {
  return { x: v.x ?? 0, y: v.y ?? 0, z: v.z ?? 0 };
}

function formatFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB'] as const;
  let value = bytes / 1024;
  let unitIndex = 0;
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }
  return `${value.toFixed(value >= 100 ? 0 : value >= 10 ? 1 : 2)} ${units[unitIndex]}`;
}

export default function App() {
  const shellRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<SplatViewer | null>(null);
  const objectUrlRef = useRef<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const animRafIdRef = useRef<number | null>(null);
  const readoutRafIdRef = useRef<number | null>(null);
  const lastReadoutTsRef = useRef(0);
  const animOriginTsRef = useRef<number | null>(null);
  const animOriginTRef = useRef(0);
  const keysPressed = useRef<Record<string, boolean>>({});
  const moveSpeedRef = useRef(1);

  const [keyframes, setKeyframes] = useState<Keyframe[]>([]);
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentT, setCurrentT] = useState(0);
  const [duration, setDuration] = useState(15);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [sensitivity, setSensitivity] = useState(1);
  const [moveSpeed, setMoveSpeed] = useState(1);
  const [isModelReady, setIsModelReady] = useState(false);
  const [status, setStatus] = useState<Status>({ type: 'idle', message: '等待加载模型' });
  const [camReadout, setCamReadout] = useState<CameraReadout>(EMPTY_READOUT);
  const [isScrubbing, setIsScrubbing] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);
  const [isDraggingModel, setIsDraggingModel] = useState(false);

  const getControls = useCallback(() => {
    const viewer = viewerRef.current;
    return viewer?.controls || viewer?.orbitControls || viewer?.cameraControls || null;
  }, []);

  const showToast = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => setToast(null), 2200);
  }, []);

  const stopAnim = useCallback(() => {
    setIsPlaying(false);
    if (animRafIdRef.current !== null) {
      cancelAnimationFrame(animRafIdRef.current);
      animRafIdRef.current = null;
    }
    const controls = getControls();
    if (controls) controls.enabled = true;
  }, [getControls]);

  const pauseAnim = useCallback(() => {
    setIsPlaying(false);
    if (animRafIdRef.current !== null) {
      cancelAnimationFrame(animRafIdRef.current);
      animRafIdRef.current = null;
    }
  }, []);

  const disposeViewer = useCallback(async () => {
    stopAnim();
    if (viewerRef.current) {
      await viewerRef.current.dispose();
      viewerRef.current = null;
    }
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = null;
    }
    setIsModelReady(false);
  }, [stopAnim]);

  const loadModel = useCallback(async (
    url: string,
    format: SceneFormat,
    label: string,
    revokeWhenReplaced = false,
    nextModelInfo?: ModelInfo,
  ) => {
    const container = containerRef.current;
    if (!container) return;

    setStatus({ type: 'loading', message: `正在加载 ${label}...` });
    setIsModelReady(false);
    setModelInfo(nextModelInfo ?? null);

    try {
      await disposeViewer();
      if (revokeWhenReplaced) objectUrlRef.current = url;

      const GS3D = await loadGaussianSplatsModule();
      const viewer = new GS3D.Viewer({
        cameraUp: [0, -1, 0],
        initialCameraPosition: [0, 2, 8],
        initialCameraLookAt: [0, 0, 0],
        rootElement: container,
        sharedMemoryForWorkers: false,
        useBuiltInControls: true,
      });

      viewerRef.current = viewer;
      viewer.init();
      viewer.start();

      const sceneFormat = format === 'splat' ? GS3D.SceneFormat.Splat : GS3D.SceneFormat.Ply;
      await viewer.addSplatScene(url, {
        format: sceneFormat,
        splatAlphaCrop: 0.1,
        showLoadingUI: true,
      });

      setCurrentT(0);
      setKeyframes([]);
      setIsModelReady(true);
      setStatus({ type: 'success', message: `已加载：${label}` });
      setModelInfo(nextModelInfo ?? { name: label, format, sizeLabel: '远程资源', source: 'remote' });
    } catch (error) {
      console.error(error);
      const message = error instanceof Error ? error.message : '模型加载失败';
      await disposeViewer();
      setStatus({ type: 'error', message });
      setModelInfo(null);
    }
  }, [disposeViewer]);

  const loadLocalFile = useCallback((file: File) => {
    const lowerName = file.name.toLowerCase();
    if (!lowerName.endsWith('.ply') && !lowerName.endsWith('.splat')) {
      setStatus({ type: 'error', message: '请选择 .ply 或 .splat 模型文件' });
      showToast('请选择 .ply 或 .splat 模型文件');
      return;
    }

    const format: SceneFormat = lowerName.endsWith('.splat') ? 'splat' : 'ply';
    const url = URL.createObjectURL(file);
    void loadModel(url, format, file.name, true, {
      name: file.name,
      format,
      sizeLabel: formatFileSize(file.size),
      source: 'local',
    });
  }, [loadModel, showToast]);

  const captureCam = useCallback(() => {
    const camera = viewerRef.current?.camera;
    if (!camera) return null;

    const position = camera.position.clone();
    const direction = new THREE.Vector3();
    camera.getWorldDirection(direction);
    const target = position.clone().add(direction.multiplyScalar(5));
    return { position, target };
  }, []);

  const addKeyframe = useCallback(() => {
    if (!viewerRef.current) {
      showToast('请先加载模型');
      return;
    }

    const cameraState = captureCam();
    if (!cameraState) return;

    setKeyframes((prev) => {
      showToast(`已添加关键帧 KF${String(prev.length + 1).padStart(2, '0')}`);
      return [...prev, { ...cameraState, id: Date.now() }];
    });
  }, [captureCam, showToast]);

  const jumpToKeyframe = useCallback((index: number) => {
    const viewer = viewerRef.current;
    const keyframe = keyframes[index];
    if (!viewer?.camera || !keyframe) return;

    viewer.camera.position.copy(keyframe.position);
    viewer.camera.lookAt(keyframe.target);

    const controls = getControls();
    if (controls?.target) {
      controls.target.copy(keyframe.target);
      controls.update?.();
    }
  }, [getControls, keyframes]);

  const buildCurves = useCallback(() => {
    if (keyframes.length < 2) return null;
    return {
      position: new THREE.CatmullRomCurve3(keyframes.map((kf) => kf.position.clone()), false, 'catmullrom', 0.5),
      target: new THREE.CatmullRomCurve3(keyframes.map((kf) => kf.target.clone()), false, 'catmullrom', 0.5),
    };
  }, [keyframes]);

  const applyAtT = useCallback((curves: ReturnType<typeof buildCurves>, t: number) => {
    const camera = viewerRef.current?.camera;
    if (!camera || !curves) return;

    const position = curves.position.getPoint(t);
    const target = curves.target.getPoint(t);
    camera.position.copy(position);
    camera.lookAt(target);

    const controls = getControls();
    if (controls?.target) {
      controls.target.copy(target);
      controls.update?.();
    }
  }, [getControls]);

  const resetTimeline = useCallback(() => {
    stopAnim();
    setCurrentT(0);
    if (keyframes.length >= 2) applyAtT(buildCurves(), 0);
  }, [applyAtT, buildCurves, keyframes.length, stopAnim]);

  const startAnim = useCallback(() => {
    if (keyframes.length < 2) {
      showToast('至少需要 2 个关键帧');
      return;
    }

    const curves = buildCurves();
    if (!curves) return;

    const controls = getControls();
    if (controls) controls.enabled = false;

    setIsPlaying(true);
    animOriginTRef.current = currentT >= 1 ? 0 : currentT;
    animOriginTsRef.current = performance.now();

    const frame = (timestamp: number) => {
      const elapsed = ((timestamp - (animOriginTsRef.current ?? timestamp)) / 1000) * playbackSpeed;
      const nextT = Math.min(animOriginTRef.current + elapsed / duration, 1);

      setCurrentT(nextT);
      applyAtT(curves, nextT);

      if (nextT >= 1) {
        stopAnim();
        return;
      }

      animRafIdRef.current = requestAnimationFrame(frame);
    };

    animRafIdRef.current = requestAnimationFrame(frame);
  }, [applyAtT, buildCurves, currentT, duration, getControls, keyframes.length, playbackSpeed, showToast, stopAnim]);

  useEffect(() => {
    moveSpeedRef.current = moveSpeed;
  }, [moveSpeed]);

  useEffect(() => {
    const controls = getControls();
    if (controls) {
      controls.rotateSpeed = sensitivity;
      controls.zoomSpeed = Math.max(0.1, sensitivity);
    }
  }, [getControls, sensitivity]);

  useEffect(() => {
    const tick = (timestamp: number) => {
      const viewer = viewerRef.current;
      const camera = viewer?.camera;
      const controls = getControls();

      if (camera) {
        if (!isPlaying && !isScrubbing) {
          const moveVector = new THREE.Vector3();
          const forward = new THREE.Vector3();
          camera.getWorldDirection(forward);
          forward.y = 0;
          forward.normalize();

          const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, -1, 0)).normalize();
          const up = new THREE.Vector3(0, -1, 0);
          const speed = moveSpeedRef.current * 0.05;

          if (keysPressed.current.KeyW) moveVector.add(forward.clone().multiplyScalar(speed));
          if (keysPressed.current.KeyS) moveVector.add(forward.clone().multiplyScalar(-speed));
          if (keysPressed.current.KeyA) moveVector.add(right.clone().multiplyScalar(-speed));
          if (keysPressed.current.KeyD) moveVector.add(right.clone().multiplyScalar(speed));
          if (keysPressed.current.ArrowUp) moveVector.add(up.clone().multiplyScalar(speed));
          if (keysPressed.current.ArrowDown) moveVector.add(up.clone().multiplyScalar(-speed));

          if (moveVector.lengthSq() > 0) {
            camera.position.add(moveVector);
            controls?.target?.add(moveVector);
            controls?.update?.();
          }
        }

        if (timestamp - lastReadoutTsRef.current > 100) {
          lastReadoutTsRef.current = timestamp;
          const target = controls?.target ?? (() => {
            const direction = new THREE.Vector3();
            camera.getWorldDirection(direction);
            return camera.position.clone().add(direction.multiplyScalar(5));
          })();

          setCamReadout({
            pos: vecToReadout(camera.position),
            target: vecToReadout(target),
          });
        }
      }

      readoutRafIdRef.current = requestAnimationFrame(tick);
    };

    readoutRafIdRef.current = requestAnimationFrame(tick);
    return () => {
      if (readoutRafIdRef.current !== null) cancelAnimationFrame(readoutRafIdRef.current);
    };
  }, [getControls, isPlaying, isScrubbing]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.target instanceof HTMLInputElement) return;

      keysPressed.current[event.code] = true;
      if (event.code === 'Space') {
        event.preventDefault();
        isPlaying ? pauseAnim() : startAnim();
      }
      if (event.code === 'KeyK') addKeyframe();
      if (event.code === 'KeyR') resetTimeline();
      if (event.code === 'Escape') resetTimeline();
    };

    const handleKeyUp = (event: KeyboardEvent) => {
      keysPressed.current[event.code] = false;
    };

    const handleWindowMouseDown = (event: MouseEvent) => {
      const controls = getControls();
      if (!controls) return;
      controls.enabled = containerRef.current?.contains(event.target as Node) ? !isPlaying : false;
    };

    const handleWindowMouseUp = () => {
      const controls = getControls();
      if (controls && !isPlaying) controls.enabled = true;
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    window.addEventListener('mousedown', handleWindowMouseDown);
    window.addEventListener('mouseup', handleWindowMouseUp);

    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
      window.removeEventListener('mousedown', handleWindowMouseDown);
      window.removeEventListener('mouseup', handleWindowMouseUp);
    };
  }, [addKeyframe, getControls, isPlaying, pauseAnim, resetTimeline, startAnim]);

  useEffect(() => {
    return () => {
      void disposeViewer();
    };
  }, [disposeViewer]);

  const statusClassName = {
    idle: 'bg-neutral-300/36 text-neutral-600 border-neutral-200/45',
    loading: 'bg-neutral-300/46 text-neutral-700 border-neutral-200/55',
    success: 'bg-emerald-50/70 text-emerald-700 border-emerald-100/80',
    error: 'bg-rose-50/70 text-rose-700 border-rose-100/80',
  }[status.type];

  const handleShellPointerMove = useCallback((event: React.PointerEvent<HTMLDivElement>) => {
    const shell = shellRef.current;
    if (!shell) return;

    const rect = shell.getBoundingClientRect();
    shell.style.setProperty('--mx', `${event.clientX - rect.left}px`);
    shell.style.setProperty('--my', `${event.clientY - rect.top}px`);
    shell.style.setProperty('--spotlight-opacity', '0.9');

    shell.querySelectorAll<HTMLElement>('.trans-text').forEach((node) => {
      const nodeRect = node.getBoundingClientRect();
      const nodeX = nodeRect.left + nodeRect.width / 2;
      const nodeY = nodeRect.top + nodeRect.height / 2;
      const distance = Math.hypot(event.clientX - nodeX, event.clientY - nodeY);
      node.classList.toggle('is-lit', distance < 190);
    });
  }, []);

  const handleShellPointerLeave = useCallback(() => {
    const shell = shellRef.current;
    shell?.style.setProperty('--spotlight-opacity', '0');
    shell?.querySelectorAll<HTMLElement>('.trans-text').forEach((node) => {
      node.classList.remove('is-lit');
    });
  }, []);

  return (
    <div
      ref={shellRef}
      onPointerMove={handleShellPointerMove}
      onPointerLeave={handleShellPointerLeave}
      className="interactive-shell w-screen h-screen grid grid-cols-[320px_1fr_288px] grid-rows-[1fr_104px] bg-[radial-gradient(circle_at_top_left,#dedede_0%,#cacaca_44%,#b6b6b6_100%)] text-neutral-900 font-sans overflow-hidden max-[920px]:grid-cols-[1fr] max-[920px]:grid-rows-[auto_1fr_auto]"
    >
      <aside className="col-start-1 row-start-1 bg-neutral-300/52 backdrop-blur-2xl border-r border-neutral-100/32 overflow-y-auto flex flex-col shadow-[8px_0_34px_rgba(30,30,30,0.12)] max-[920px]:col-start-1 max-[920px]:row-start-1 max-[920px]:max-h-[260px] max-[920px]:border-r-0 max-[920px]:border-b">
        <div className="px-5 py-5 border-b border-neutral-100/32">
          <p className="text-[11px] uppercase tracking-[0.18em] text-neutral-500 mb-2">Flight Path Studio</p>
          <h1 className="text-[18px] font-semibold text-neutral-950 leading-tight">
            <TransText cn="3DGS 飞行路径可视化系统" en="3DGS Flight Path Visualizer" />
          </h1>
          <p className="text-[12px] text-neutral-500 mt-2 leading-relaxed">
            <TransText cn="高斯溅射场景浏览、关键帧采集与飞行动画预览。" en="Gaussian splat scene review, keyframe capture, and flight preview." />
          </p>
        </div>

        <section className="px-5 py-4 border-b border-neutral-100/30">
          <SectionTitle><TransText cn="模型加载" en="Model Loading" /></SectionTitle>
          <label
            onDragEnter={(event) => {
              event.preventDefault();
              setIsDraggingModel(true);
            }}
            onDragOver={(event) => {
              event.preventDefault();
              setIsDraggingModel(true);
            }}
            onDragLeave={(event) => {
              if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
                setIsDraggingModel(false);
              }
            }}
            onDrop={(event) => {
              event.preventDefault();
              setIsDraggingModel(false);
              const file = event.dataTransfer.files?.[0];
              if (file) loadLocalFile(file);
            }}
            className={`relative block border border-dashed rounded-[10px] p-4 text-center cursor-pointer transition-all shadow-[inset_0_1px_0_rgba(255,255,255,0.22)] ${
              isDraggingModel
                ? 'border-neutral-900/45 bg-neutral-100/60 shadow-[0_16px_34px_rgba(30,30,30,0.16)]'
                : 'border-neutral-100/42 bg-neutral-400/24 hover:bg-neutral-200/34 hover:border-neutral-100/70'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".ply,.splat"
              className="absolute inset-0 opacity-0 cursor-pointer w-full"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                loadLocalFile(file);
                event.currentTarget.value = '';
              }}
            />
            <Upload size={19} className="mx-auto mb-2 text-neutral-700" />
            <span className="block text-[13px] mb-1 font-medium text-neutral-900">
              <TransText cn={isDraggingModel ? '松开以上传模型' : '选择或拖入模型文件'} en={isDraggingModel ? 'Drop to load model' : 'Choose or drop a model'} />
            </span>
            <span className="text-[11px] text-neutral-500"><TransText cn="支持 .ply / .splat，本地读取不上传服务器" en="Supports .ply / .splat. Files stay in your browser." /></span>
          </label>
          <button
            type="button"
            onClick={() => loadModel(DEMO_SCENE_URL, 'splat', 'train.splat（演示）', false, {
              name: 'train.splat（演示）',
              format: 'splat',
              sizeLabel: '远程资源',
              source: 'remote',
            })}
            className="w-full mt-3 flex items-center justify-center gap-1.5 p-2.5 bg-neutral-950 text-white rounded-[10px] text-[12.5px] hover:bg-neutral-800 transition-all shadow-[0_10px_24px_rgba(30,30,30,0.16)]"
          >
            <TransText cn="加载演示场景" en="Load Demo Scene" />
          </button>
          {modelInfo && (
            <div className="mt-3 p-2.5 rounded-[10px] bg-neutral-100/36 border border-neutral-100/42 text-[11.5px] text-neutral-700">
              <div className="flex items-start gap-2">
                <HardDrive size={15} className="mt-0.5 text-neutral-800 shrink-0" />
                <div className="min-w-0">
                  <div className="font-medium text-neutral-900 truncate" title={modelInfo.name}>{modelInfo.name}</div>
                  <div className="mt-0.5 font-mono text-[10.5px] text-neutral-500">
                    {modelInfo.format.toUpperCase()} · {modelInfo.sizeLabel} · <TransText cn={modelInfo.source === 'local' ? '本地浏览器文件' : '在线演示模型'} en={modelInfo.source === 'local' ? 'Local browser file' : 'Online demo'} />
                  </div>
                </div>
              </div>
            </div>
          )}
          <div className={`mt-3 p-2.5 rounded-[10px] border text-[11.5px] leading-relaxed backdrop-blur-xl ${statusClassName}`}>
            <TransText cn={status.message} en={translateStatusMessage(status.message)} />
          </div>
        </section>

        <section className="px-5 py-4 border-b border-neutral-100/30">
          <SectionTitle><TransText cn="实时相机参数" en="Live Camera Data" /></SectionTitle>
          <ReadoutGrid title={<TransText cn="位置 Position（相机）" en="Position (Camera)" />} values={camReadout.pos} />
          <div className="mt-3">
            <ReadoutGrid title={<TransText cn="目标 Look-at（中心点）" en="Look-at Target (Center)" />} values={camReadout.target} />
          </div>
        </section>

        <section className="px-5 py-4 border-b border-neutral-100/30">
          <SectionTitle><TransText cn="路径参数" en="Path Settings" /></SectionTitle>
          <Slider label={<TransText cn="总时长" en="Duration" />} min={3} max={60} step={1} value={duration} onChange={setDuration} suffix="s" />
        </section>

        <section className="px-5 py-4 border-b border-neutral-100/30">
          <SectionTitle><TransText cn="控制设置" en="Controls" /></SectionTitle>
          <Slider label={<TransText cn="旋转灵敏度" en="Orbit Sensitivity" />} min={0.1} max={5} step={0.1} value={sensitivity} onChange={setSensitivity} precision={1} />
          <Slider label={<TransText cn="移动速度" en="Move Speed" />} min={0.1} max={10} step={0.1} value={moveSpeed} onChange={setMoveSpeed} precision={1} />
        </section>

        <section className="px-5 py-4 pb-6">
          <SectionTitle><TransText cn="快捷键" en="Shortcuts" /></SectionTitle>
          <div className="font-mono text-[10.5px] leading-[2.1] text-neutral-500">
            <ShortcutKey value="Space" /> <TransText cn="播放 / 暂停" en="Play / Pause" />
            <br />
            <ShortcutKey value="K" /> <TransText cn="添加当前关键帧" en="Add Current Keyframe" />
            <br />
            <ShortcutKey value="R" /> <TransText cn="回到起点" en="Return to Start" />
            <br />
            <ShortcutKey value="Esc" /> <TransText cn="停止动画" en="Stop Animation" />
          </div>
        </section>
      </aside>

      <main ref={containerRef} className="col-start-2 row-start-1 relative overflow-hidden bg-[#121212] max-[920px]:col-start-1 max-[920px]:row-start-2">
        <div className="absolute inset-0 pointer-events-none border-x border-white/10" />
        {!isModelReady && (
          <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 pointer-events-none bg-[linear-gradient(145deg,#d8d8d8,#b7b7b7)]">
            <div className="w-[72px] h-[72px] rounded-full border border-neutral-100/38 bg-neutral-300/44 backdrop-blur-xl flex items-center justify-center text-neutral-600 shadow-[0_18px_42px_rgba(30,30,30,0.14)]">
              <Upload size={22} />
            </div>
            <div className="hint-title"><TransText cn="等待模型" en="Waiting for Model" /></div>
            <div className="hint-sub"><TransText cn="从左侧面板加载 .ply 或 .splat 文件" en="Load a .ply or .splat file from the left panel" /></div>
          </div>
        )}
      </main>

      <aside className="col-start-3 row-start-1 bg-neutral-300/52 backdrop-blur-2xl border-l border-neutral-100/32 overflow-hidden flex flex-col shadow-[-8px_0_34px_rgba(30,30,30,0.12)] max-[920px]:hidden">
        <div className="px-5 py-4 border-b border-neutral-100/32 flex items-center gap-2 sticky top-0 z-10 bg-neutral-300/50 backdrop-blur-2xl">
          <h2 className="text-[13px] font-semibold text-neutral-950"><TransText cn="飞行关键帧" en="Flight Keyframes" /></h2>
          <span className="ml-auto font-mono text-[10px] bg-neutral-400/24 text-neutral-700 px-2 py-1 rounded-full border border-neutral-100/35">{keyframes.length} <TransText cn="帧" en="frames" /></span>
        </div>

        <div className="p-5 border-b border-neutral-100/30 shrink-0">
          <button
            type="button"
            onClick={addKeyframe}
            className="w-full flex items-center justify-center gap-1.5 p-2.5 bg-neutral-950 text-white rounded-[10px] text-[12.5px] font-medium hover:bg-neutral-800 transition-all shadow-[0_10px_24px_rgba(30,30,30,0.14)]"
          >
            <Plus size={16} /> <TransText cn="记录当前视角" en="Capture View" />
          </button>
          <button
            type="button"
            onClick={() => {
              if (keyframes.length === 0) return;
              if (window.confirm(`确定清空全部 ${keyframes.length} 个关键帧？`)) {
                setKeyframes([]);
                setCurrentT(0);
                showToast('已清空所有关键帧');
              }
            }}
            className="w-full mt-2 flex items-center justify-center gap-1.5 p-2.5 bg-neutral-400/24 border border-neutral-100/35 rounded-[10px] text-[12.5px] text-neutral-700 hover:bg-neutral-200/34 hover:text-neutral-950 transition-all"
          >
            <Trash2 size={16} /> <TransText cn="清空所有关键帧" en="Clear Keyframes" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 pt-0 pb-5">
          <div className="flex flex-col gap-2 mt-5">
            {keyframes.length === 0 ? (
              <div className="text-center py-8 text-neutral-500 text-[12px] leading-relaxed border border-dashed border-neutral-100/35 rounded-[10px] bg-neutral-400/18">
                <TransText cn="暂无关键帧" en="No keyframes yet" />
                <br />
                <span className="text-[11px]"><TransText cn="调整视角后点击上方按钮" en="Adjust the view, then click the button above" /></span>
              </div>
            ) : (
              keyframes.map((keyframe, index) => (
                <div
                  key={keyframe.id}
                  onClick={() => jumpToKeyframe(index)}
                  className="group bg-neutral-400/20 backdrop-blur-xl border border-neutral-100/35 rounded-[10px] p-3 flex items-center gap-3 cursor-pointer hover:bg-neutral-200/34 hover:border-neutral-100/60 hover:shadow-sm transition-all animate-[kfIn_0.18s_ease-out]"
                >
                  <div className="w-7 h-7 rounded-full bg-neutral-200/70 text-neutral-700 flex items-center justify-center font-mono text-[10px]">{index + 1}</div>
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold text-[13px] text-neutral-900">KF {String(index + 1).padStart(2, '0')}</div>
                    <div className="font-mono text-[9.5px] text-neutral-400 truncate mt-0.5">
                      {keyframe.position.x.toFixed(2)}, {keyframe.position.y.toFixed(2)}, {keyframe.position.z.toFixed(2)}
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-label={`删除关键帧 ${index + 1}`}
                    onClick={(event) => {
                      event.stopPropagation();
                      setKeyframes((prev) => prev.filter((_, i) => i !== index));
                    }}
                    className="opacity-0 group-hover:opacity-100 p-1.5 text-rose-500 border border-rose-100/70 rounded-[7px] hover:bg-rose-50/70 transition-all"
                  >
                    <X size={12} />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </aside>

      <footer className="col-start-1 col-end-4 row-start-2 bg-neutral-300/54 backdrop-blur-2xl border-t border-neutral-100/34 flex items-center gap-5 px-6 shadow-[0_-8px_34px_rgba(30,30,30,0.12)] max-[920px]:col-start-1 max-[920px]:row-start-3 max-[920px]:gap-3 max-[920px]:px-3">
        <div className="flex items-center gap-2 shrink-0">
          <IconButton label="回到起点" onClick={resetTimeline}>
            <RotateCcw size={14} />
          </IconButton>
          <button
            type="button"
            aria-label={isPlaying ? '暂停' : '播放'}
            onClick={() => (isPlaying ? pauseAnim() : startAnim())}
            className={`w-[40px] h-[40px] border rounded-full flex items-center justify-center transition-all ${
              isPlaying ? 'border-neutral-950 text-white bg-neutral-950' : 'border-neutral-100/42 bg-neutral-400/20 text-neutral-800 hover:border-neutral-100/70 hover:bg-neutral-200/34'
            }`}
          >
            {isPlaying ? <Pause size={16} /> : <Play size={16} className="ml-0.5" />}
          </button>
          <IconButton label="停止" onClick={() => { stopAnim(); setCurrentT(0); }}>
            <Square size={14} />
          </IconButton>
        </div>

        <div className="font-mono text-[11.5px] text-neutral-600 shrink-0 min-w-[82px] max-[620px]:hidden">
          {(currentT * duration).toFixed(1)} / {duration}.0s
        </div>

        <div className="flex-1 flex flex-col gap-1.5 min-w-0">
          <div className="relative h-3.5">
            {keyframes.length >= 2 && keyframes.map((_, index) => {
              const t = index / (keyframes.length - 1);
              return (
                <button
                  key={index}
                  type="button"
                  onClick={() => jumpToKeyframe(index)}
                  className="absolute w-[10px] h-[10px] rounded-full bg-neutral-500 border-2 border-white/90 -translate-x-1/2 top-1/2 -mt-[5px] shadow-sm cursor-pointer hover:scale-125 transition-transform"
                  style={{ left: `${t * 100}%` }}
                  title={`KF ${index + 1}`}
                  aria-label={`跳转到关键帧 ${index + 1}`}
                />
              );
            })}
          </div>
          <div className="relative h-1.5 bg-neutral-400/28 rounded-full cursor-pointer shadow-[inset_0_1px_2px_rgba(30,30,30,0.16)]">
            <div className="absolute left-0 top-0 h-full bg-neutral-950 rounded-full" style={{ width: `${currentT * 100}%` }} />
            <input
              type="range"
              aria-label="时间轴"
              min="0"
              max="10000"
              value={Math.round(currentT * 10000)}
              onMouseDown={() => {
                setIsScrubbing(true);
                if (isPlaying) pauseAnim();
                const controls = getControls();
                if (controls) controls.enabled = false;
              }}
              onMouseUp={() => {
                setIsScrubbing(false);
                const controls = getControls();
                if (controls && !isPlaying) controls.enabled = true;
              }}
              onChange={(event) => {
                const nextT = Number.parseInt(event.target.value, 10) / 10000;
                setCurrentT(nextT);
                applyAtT(buildCurves(), nextT);
              }}
              className="absolute inset-[-10px_0] opacity-0 cursor-pointer w-full h-auto"
            />
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0 max-[620px]:hidden">
          <span className="text-[10.5px] text-neutral-500"><TransText cn="速度" en="Speed" /></span>
          {[0.5, 1, 2, 4].map((speed) => (
            <button
              key={speed}
              type="button"
              onClick={() => setPlaybackSpeed(speed)}
              className={`px-2 py-1 border rounded-[6px] font-mono text-[10.5px] transition-all ${
                playbackSpeed === speed ? 'border-neutral-950 text-white bg-neutral-950' : 'border-neutral-100/38 bg-neutral-400/18 text-neutral-600 hover:border-neutral-100/65 hover:text-neutral-900 hover:bg-neutral-200/32'
              }`}
            >
              {speed}x
            </button>
          ))}
        </div>
      </footer>

      <div className={`fixed bottom-[130px] left-1/2 -translate-x-1/2 bg-neutral-950/92 text-white border border-white/10 px-[18px] py-[9px] rounded-[10px] font-mono text-[11.5px] transition-all pointer-events-none z-[200] shadow-lg backdrop-blur-xl ${toast ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-2.5'}`}>
        <TransText cn={toast ?? ''} en={translateStatusMessage(toast ?? '')} />
      </div>
    </div>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return <div className="text-[11px] font-medium text-neutral-500 mb-3">{children}</div>;
}

function ReadoutGrid({ title, values }: { title: React.ReactNode; values: Record<'x' | 'y' | 'z', number> }) {
  return (
    <>
      <div className="font-mono text-[9px] text-neutral-400 tracking-[0.12em] mb-1.5 uppercase">{title}</div>
      <div className="grid grid-cols-3 gap-1">
        {AXES.map((axis) => {
          const key = axis.toLowerCase() as 'x' | 'y' | 'z';
          return (
            <div key={axis} className="bg-neutral-400/18 border border-neutral-100/34 rounded-[8px] p-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.18)]">
              <div className="font-mono text-[8.5px] text-neutral-400 tracking-wider mb-0.5">{axis}</div>
              <div className="font-mono text-[11px] text-neutral-800 truncate">{values[key].toFixed(3)}</div>
            </div>
          );
        })}
      </div>
    </>
  );
}

function Slider({
  label,
  min,
  max,
  step,
  value,
  onChange,
  precision = 0,
  suffix = '',
}: {
  label: React.ReactNode;
  min: number;
  max: number;
  step: number;
  value: number;
  onChange: (value: number) => void;
  precision?: number;
  suffix?: string;
}) {
  return (
    <div className="flex items-center gap-2 mb-2">
      <span className="text-[11.5px] text-neutral-500 min-w-[72px]">{label}</span>
      <input
        type="range"
        min={min}
        max={max}
        value={value}
        step={step}
        onChange={(event) => onChange(Number.parseFloat(event.target.value))}
        className="flex-1 h-[3px] bg-neutral-400/28 rounded-full appearance-none cursor-pointer accent-neutral-950"
      />
      <span className="font-mono text-[11px] text-neutral-800 min-w-[34px] text-right">
        {value.toFixed(precision)}
        {suffix}
      </span>
    </div>
  );
}

function ShortcutKey({ value }: { value: string }) {
  return <span className="inline-block min-w-[48px] text-neutral-900">{value}</span>;
}

function IconButton({ label, onClick, children }: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className="w-[36px] h-[36px] border border-neutral-100/42 bg-neutral-400/20 text-neutral-700 rounded-full flex items-center justify-center hover:border-neutral-100/70 hover:text-neutral-950 hover:bg-neutral-200/34 transition-all"
    >
      {children}
    </button>
  );
}

function TransText({ cn, en }: { cn: string; en: string }) {
  return (
    <span className="trans-text" data-en={en}>
      <span className="trans-cn">{cn}</span>
      <span className="trans-en" aria-hidden="true">{en}</span>
    </span>
  );
}

function translateStatusMessage(message: string) {
  if (!message) return '';
  if (message === '等待加载模型') return 'Waiting for model';
  if (message === '模型加载失败') return 'Model failed to load';
  if (message === '请先加载模型') return 'Please load a model first';
  if (message === '请选择 .ply 或 .splat 模型文件') return 'Please choose a .ply or .splat model file';
  if (message === '至少需要 2 个关键帧') return 'At least 2 keyframes required';
  if (message === '已清空所有关键帧') return 'All keyframes cleared';
  if (message.startsWith('正在加载 ')) return message.replace('正在加载 ', 'Loading ');
  if (message.startsWith('已加载：')) return message.replace('已加载：', 'Loaded: ');
  if (message.startsWith('已添加关键帧 ')) return message.replace('已添加关键帧 ', 'Added keyframe ');
  return message;
}
