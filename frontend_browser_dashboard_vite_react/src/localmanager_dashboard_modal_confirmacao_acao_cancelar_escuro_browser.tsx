import { useEffect, useId, type ReactNode } from "react";

type LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowserProps = {
  open: boolean;
  title: string;
  children: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  /** Quando true, o botão de confirmação desativa e mostra estado de espera. */
  confirmDisabled?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
};

/**
 * Diálogo de confirmação (fundo escuro) alinhado ao manifest modal e à paleta do painel.
 */
export function LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowser(
  props: LocalmanagerDashboardModalConfirmacaoAcaoCancelarEscuroBrowserProps,
) {
  const {
    open,
    title,
    children,
    confirmLabel,
    cancelLabel = "Cancelar",
    confirmDisabled = false,
    onConfirm,
    onCancel,
  } = props;
  const titleId = useId();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);

  if (!open) return null;

  return (
    <div
      className="modal-overlay"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onCancel();
      }}
    >
      <div
        className="modal-dialog modal-dialog-confirm"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-header">
          <h2 id={titleId} className="modal-title">
            {title}
          </h2>
        </div>
        <div className="modal-confirm-body config-hint">{children}</div>
        <div className="modal-confirm-actions form-actions">
          <button
            type="button"
            className="btn-secondary"
            disabled={confirmDisabled}
            onClick={onCancel}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className="btn-danger"
            disabled={confirmDisabled}
            onClick={onConfirm}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
