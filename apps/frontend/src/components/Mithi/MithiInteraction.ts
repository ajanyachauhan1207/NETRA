export interface MithiInteractionCallbacks {
  onClick: () => void;
  onPetStart: () => void;
  onPetStroke: () => void;
  onPetEnd: () => void;
  onDragStart: () => void;
  onDragMove: (x: number, y: number) => void;
  onDragEnd: (x: number, y: number) => void;
}

/**
 * Handles click, head/body petting, and free-roaming drag-and-drop gestures.
 * Distinguishes gentle petting strokes on MITHI from dragging MITHI across the UI.
 */
export class MithiInteraction {
  public isHovered = false;
  public isPetting = false;
  public isDragging = false;
  public lastInteractionAt = performance.now();

  private pointerDown = false;
  private startX = 0;
  private startY = 0;
  private lastX = 0;
  private lastY = 0;
  private offsetX = 0;
  private offsetY = 0;
  private totalMove = 0;
  private lastChirpAt = 0;
  private holdTimer: number | null = null;

  public onPointerDown(
    clientX: number,
    clientY: number,
    currentX: number,
    currentY: number,
    cb: MithiInteractionCallbacks,
  ): void {
    this.pointerDown = true;
    this.isDragging = false;
    this.isPetting = true;
    this.startX = clientX;
    this.startY = clientY;
    this.lastX = clientX;
    this.lastY = clientY;
    this.offsetX = currentX - clientX;
    this.offsetY = currentY - clientY;
    this.totalMove = 0;
    this.lastInteractionAt = performance.now();
    cb.onPetStart();

    if (this.holdTimer) window.clearTimeout(this.holdTimer);
    this.holdTimer = window.setTimeout(() => {
      if (this.pointerDown && !this.isDragging) {
        cb.onPetStroke();
      }
    }, 320);
  }

  public onPointerMove(clientX: number, clientY: number, shiftKey: boolean, cb: MithiInteractionCallbacks): void {
    if (!this.pointerDown) return;
    const dx = clientX - this.lastX;
    const dy = clientY - this.lastY;
    this.lastX = clientX;
    this.lastY = clientY;
    this.totalMove += Math.hypot(dx, dy);
    this.lastInteractionAt = performance.now();

    const distFromStart = Math.hypot(clientX - this.startX, clientY - this.startY);

    // Dragging: move beyond 16px (or holding Shift) repositions MITHI across the interface
    if (!this.isDragging && (distFromStart > 22 || (shiftKey && distFromStart > 6))) {
      this.isDragging = true;
      this.isPetting = false;
      cb.onDragStart();
    }

    if (this.isDragging) {
      cb.onDragMove(clientX + this.offsetX, clientY + this.offsetY);
      return;
    }

    // Small rhythmic strokes on MITHI count as petting!
    if (this.totalMove > 6) {
      const now = performance.now();
      if (now - this.lastChirpAt > 850) {
        this.lastChirpAt = now;
        cb.onPetStroke();
      }
    }
  }

  public onPointerUp(cb: MithiInteractionCallbacks): void {
    if (!this.pointerDown) return;
    if (this.holdTimer) {
      window.clearTimeout(this.holdTimer);
      this.holdTimer = null;
    }

    const wasDrag = this.isDragging;
    const wasTap = !wasDrag && this.totalMove < 7;
    const finalX = this.lastX + this.offsetX;
    const finalY = this.lastY + this.offsetY;

    this.pointerDown = false;
    this.isDragging = false;
    this.isPetting = false;
    this.lastInteractionAt = performance.now();

    if (wasDrag) {
      cb.onDragEnd(finalX, finalY);
    } else {
      cb.onPetEnd();
      if (wasTap) {
        cb.onClick();
      }
    }
  }
}
