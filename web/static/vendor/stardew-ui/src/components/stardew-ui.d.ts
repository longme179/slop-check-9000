export type SdvSoundEvent = 'click' | 'tab' | 'hover' | 'open' | 'close' | 'select' | 'reveal' | (string & {});
export type SdvSoundHandler = (eventName: SdvSoundEvent) => void;

export function setSdvSoundHandler(fn: SdvSoundHandler | null): void;
export function playSdvSound(eventName: SdvSoundEvent): void;
export function createRetroBlipSound(): SdvSoundHandler;
export function createCozyWoodSound(): SdvSoundHandler;

export function setSdvScale(scale: 2 | 3 | 4 | string | number, root?: HTMLElement): void;
export function initSdvTabs(root?: Document | HTMLElement): void;
export function initSdvButtons(root?: Document | HTMLElement): void;
export function initSdvTooltip(tooltipEl: HTMLElement | null, root?: Document | HTMLElement): void;

export function openSdvModal(modal: HTMLElement | null, trigger?: Element | null): void;
export function closeSdvModal(modal?: HTMLElement | null): void;
export function initSdvModals(root?: Document | HTMLElement): void;

export function showSdvToast(toastEl: HTMLElement | null, message: string, durationMs?: number): void;
export function updateSdvBar(fillEl: HTMLElement, pct: number, options?: { vertical?: boolean }): void;
