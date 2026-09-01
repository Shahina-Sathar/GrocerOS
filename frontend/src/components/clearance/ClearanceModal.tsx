import { useState, useEffect, useRef } from "react";
import { Modal } from "../ui/Modal";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";
import { clearanceService, ClearanceStatus } from "../../services/clearanceService";
import { getApiError } from "../../services/api";
import { formatMoney } from "../../utils/formatters";

interface ClearanceModalProps {
  isOpen: boolean;
  onClose: () => void;
  productId: number;
  productName: string;
  sellingPrice: number;
  currentClearance: {
    isClearance: boolean;
    clearancePrice: number | null;
    clearanceDiscountPercent: number | null;
    clearanceImageUrl: string | null;
    clearanceDescription: string | null;
  };
  onSaved: (status: ClearanceStatus) => void;
}

type PriceMode = "fixed" | "percent";

export function ClearanceModal({ isOpen, onClose, productId, productName, sellingPrice, currentClearance, onSaved }: ClearanceModalProps) {
  const [priceMode, setPriceMode] = useState<PriceMode>("fixed");
  const [fixedPrice, setFixedPrice] = useState("");
  const [discountPercent, setDiscountPercent] = useState("");
  const [description, setDescription] = useState("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const isEditing = currentClearance.isClearance;

  useEffect(() => {
    if (isOpen) {
      if (currentClearance.isClearance) {
        if (currentClearance.clearancePrice) {
          setPriceMode("fixed");
          setFixedPrice(String(currentClearance.clearancePrice));
        } else if (currentClearance.clearanceDiscountPercent) {
          setPriceMode("percent");
          setDiscountPercent(String(currentClearance.clearanceDiscountPercent));
        }
        setDescription(currentClearance.clearanceDescription ?? "");
        setImagePreview(currentClearance.clearanceImageUrl);
      } else {
        setPriceMode("fixed");
        setFixedPrice(String(sellingPrice));
        setDiscountPercent("");
        setDescription("");
        setImagePreview(null);
      }
      setImageFile(null);
      setError("");
    }
  }, [isOpen, currentClearance, sellingPrice]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImageFile(file);
    const reader = new FileReader();
    reader.onload = () => setImagePreview(reader.result as string);
    reader.readAsDataURL(file);
  };

  const handleSave = async () => {
    setIsSubmitting(true);
    setError("");

    try {
      if (isEditing) {
        // Remove existing clearance first, then re-mark
        await clearanceService.removeClearance(productId);
      }

      const payload: {
        clearance_price?: number | null;
        clearance_discount_percent?: number | null;
        clearance_description?: string | null;
      } = {};

      if (priceMode === "fixed") {
        const price = Number(fixedPrice);
        if (isNaN(price) || price <= 0) {
          throw new Error("Please enter a valid clearance price");
        }
        payload.clearance_price = price;
      } else {
        const pct = Number(discountPercent);
        if (isNaN(pct) || pct <= 0 || pct > 100) {
          throw new Error("Please enter a valid discount percentage (1-100)");
        }
        payload.clearance_discount_percent = pct;
      }

      if (description.trim()) {
        payload.clearance_description = description.trim();
      }

      const result = await clearanceService.markClearance(productId, payload);

      // Upload image if selected
      if (imageFile) {
        const imgResult = await clearanceService.uploadImage(productId, imageFile);
        result.clearance_image_url = imgResult.image_url;
      }

      onSaved(result);
      onClose();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRemove = async () => {
    if (!confirm(`Remove "${productName}" from clearance?`)) return;

    setIsSubmitting(true);
    setError("");
    try {
      await clearanceService.removeClearance(productId);
      onSaved({
        product_id: productId,
        is_clearance: false,
        clearance_price: null,
        clearance_discount_percent: null,
        clearance_image_url: null,
        clearance_description: null,
        synced_to_whatsapp: false,
      });
      onClose();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const effectivePrice = priceMode === "fixed"
    ? Number(fixedPrice) || 0
    : sellingPrice * (1 - (Number(discountPercent) || 0) / 100);

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={isEditing ? "Edit Clearance" : "Mark as Clearance"}>
      <div className="space-y-4">
        <p className="text-sm font-medium">
          {productName}
          <span className="ml-2 text-sm font-normal text-slate-500">
            (Rs {formatMoney(sellingPrice)} regular)
          </span>
        </p>

        {error && (
          <div className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            {error}
          </div>
        )}

        {/* Price mode toggle */}
        <div className="flex gap-2 rounded-md border border-slate-200 p-1">
          <button
            type="button"
            className={`flex-1 rounded-md px-3 py-1.5 text-sm font-medium ${
              priceMode === "fixed" ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
            onClick={() => setPriceMode("fixed")}
          >
            Fixed Price
          </button>
          <button
            type="button"
            className={`flex-1 rounded-md px-3 py-1.5 text-sm font-medium ${
              priceMode === "percent" ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
            onClick={() => setPriceMode("percent")}
          >
            % Discount
          </button>
        </div>

        {priceMode === "fixed" ? (
          <Input
            label="Clearance Price (Rs)"
            type="number"
            min="0"
            step="0.01"
            value={fixedPrice}
            onChange={(e) => setFixedPrice(e.target.value)}
            placeholder="e.g. 60"
          />
        ) : (
          <Input
            label="Discount Percentage"
            type="number"
            min="0"
            max="100"
            step="1"
            value={discountPercent}
            onChange={(e) => setDiscountPercent(e.target.value)}
            placeholder="e.g. 25"
          />
        )}

        {effectivePrice > 0 && (
          <p className="text-sm text-teal-700 font-medium">
            Effective price: Rs {formatMoney(effectivePrice)}
          </p>
        )}

        <Input
          label="Description (optional)"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="e.g. Expiring soon - grab it now!"
        />

        {/* Image upload */}
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Image (optional)</label>
          <input
            ref={fileRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={handleFileChange}
            className="block w-full text-sm text-slate-500 file:mr-4 file:rounded-md file:border-0 file:bg-teal-50 file:px-4 file:py-2 file:text-sm file:font-medium file:text-teal-700 hover:file:bg-teal-100"
          />
          {imagePreview && (
            <div className="mt-2">
              <img
                src={imagePreview}
                alt="Preview"
                className="h-24 w-24 rounded-md border border-slate-200 object-cover"
              />
            </div>
          )}
        </div>

        <div className="flex gap-2 pt-2">
          <Button onClick={handleSave} loading={isSubmitting} className="flex-1">
            {isEditing ? "Update Clearance" : "Mark as Clearance"}
          </Button>
          {isEditing && (
            <Button variant="danger" onClick={handleRemove} loading={isSubmitting}>
              Remove
            </Button>
          )}
        </div>
      </div>
    </Modal>
  );
}
