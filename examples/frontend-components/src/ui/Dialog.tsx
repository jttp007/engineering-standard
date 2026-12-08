import { useEffect, useId, useRef, type ReactNode } from "react";

export interface DialogProps {
  open: boolean;
  title: ReactNode;
  children: ReactNode;
  /** Called when the dialog closes for any reason, including Escape. */
  onClose: () => void;
  /** Buttons for the footer. A button with value="cancel" or "confirm" closes the dialog. */
  actions: ReactNode;
}

// A modal built on the native <dialog> element: showModal() makes the rest of the page inert,
// moves focus into the dialog, closes on Escape, and returns focus to the opener on close.
export function Dialog({ open, title, children, onClose, actions }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (dialog === null) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog ref={ref} className="dialog" aria-labelledby={titleId} onClose={onClose}>
      <form method="dialog" className="dialog__form">
        <h2 id={titleId} className="dialog__title">{title}</h2>
        <div className="dialog__body">{children}</div>
        <div className="dialog__actions">{actions}</div>
      </form>
    </dialog>
  );
}
