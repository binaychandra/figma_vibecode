import { FileText, ImageIcon, X } from "lucide-react";

export function readImages(files: File[]) {
  return Promise.all(files.map(file => new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve((reader.result as string).split(",")[1]);
    reader.onerror = () => reject(new Error(`Couldn’t read ${file.name}. Try another image.`));
    reader.readAsDataURL(file);
  })));
}

export function Attachment({ file, remove, disabled }: {
  file: File;
  remove: () => void;
  disabled: boolean;
}) {
  const Icon = file.type.startsWith("image/") ? ImageIcon : FileText;
  return (
    <span className="attachment">
      <Icon size={16} aria-hidden />
      <span className="truncate">{file.name}</span>
      <button type="button" className="icon-button" disabled={disabled} onClick={remove} aria-label={`Remove ${file.name}`}>
        <X size={16} aria-hidden />
      </button>
    </span>
  );
}
