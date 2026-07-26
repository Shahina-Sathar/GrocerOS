import { useState, useEffect } from "react";
import { Modal } from "../ui/Modal";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";

interface StockAdjustmentModalProps {
  isOpen: boolean;
  onClose: () => void;
  productName: string;
  currentStock: number;
  onSubmit: (quantity: number, reason: string) => Promise<void>;
}

export function StockAdjustmentModal({
  isOpen,
  onClose,
  productName,
  currentStock,
  onSubmit,
}: StockAdjustmentModalProps) {
  const [quantity, setQuantity] = useState("");
  const [reason, setReason] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (isOpen) {
      setQuantity("");
      setReason("");
      setError("");
    }
  }, [isOpen]);

  const handleSubmit = async () => {
    const qty = Number(quantity);
    if (!Number.isFinite(qty) || qty === 0) {
      setError("Quantity must be a non-zero number");
      return;
    }
    if (currentStock + qty < 0) {
      setError("Stock cannot go below zero");
      return;
    }
    if (!reason.trim()) {
      setError("Reason is required");
      return;
    }

    setIsSubmitting(true);
    setError("");
    try {
      await onSubmit(qty, reason.trim());
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Adjustment failed");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`Adjust Stock: ${productName}`}>
      <div className="grid gap-4">
        <div className="rounded-md bg-slate-50 px-3 py-2 text-sm">
          <span className="text-slate-600">Current stock:</span>
          <span className="ml-2 font-semibold">{currentStock}</span>
        </div>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            {error}
          </div>
        )}

        <Input
          label="Quantity change"
          type="number"
          step="any"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          placeholder="Positive to add, negative to remove"
          autoFocus
        />
        <Input
          label="Reason"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder="e.g. Purchase received, Damage, etc."
        />

        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={handleSubmit} loading={isSubmitting}>
            Apply
          </Button>
        </div>
      </div>
    </Modal>
  );
}
