import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";

interface Props {
  onFileSelect: (file: File) => void;
}

export default function DocumentUpload({ onFileSelect }: Props) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      if (acceptedFiles.length > 0) {
        setSelectedFile(acceptedFiles[0]);
        onFileSelect(acceptedFiles[0]);
      }
    },
    [onFileSelect]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
    },
    maxFiles: 1,
    maxSize: 50 * 1024 * 1024,
  });

  return (
    <div
      {...getRootProps()}
      className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
        isDragActive ? "border-[#2E86C1] bg-blue-50" : "border-gray-300 hover:border-[#2E86C1]"
      }`}
    >
      <input {...getInputProps()} />
      {selectedFile ? (
        <div>
          <p className="text-[#1B4F72] font-semibold">{selectedFile.name}</p>
          <p className="text-sm text-gray-500 mt-1">
            {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
          </p>
          <p className="text-xs text-gray-400 mt-2">Drop a new file to replace</p>
        </div>
      ) : (
        <div>
          <p className="text-gray-600 font-medium">
            {isDragActive ? "Drop the file here" : "Drag & drop a PDF or DOCX file here"}
          </p>
          <p className="text-sm text-gray-400 mt-1">or click to browse (max 50MB)</p>
        </div>
      )}
    </div>
  );
}
