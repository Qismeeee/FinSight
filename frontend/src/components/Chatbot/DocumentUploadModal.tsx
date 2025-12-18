/**
 * DocumentUploadModal - PDF Upload Component
 * FIXES: PDF upload not working for queries
 */
import React, { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { X, Upload, File, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { cn } from '../../lib/utils';
import { apiClient } from '../../services/api';
import toast from 'react-hot-toast';

interface DocumentUploadModalProps {
  onClose: () => void;
}

export const DocumentUploadModal: React.FC<DocumentUploadModalProps> = ({
  onClose,
}) => {
  const [uploadedFiles, setUploadedFiles] = useState<
    Array<{ file: File; status: 'uploading' | 'success' | 'error'; message?: string }>
  >([]);

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    for (const file of acceptedFiles) {
      // Add to list as uploading
      setUploadedFiles((prev) => [
        ...prev,
        { file, status: 'uploading' },
      ]);

      try {
        // Upload file
        const response = await apiClient.uploadDocument(file);

        // Update status to success
        setUploadedFiles((prev) =>
          prev.map((item) =>
            item.file === file
              ? {
                  file,
                  status: 'success',
                  message: response.message || 'Document uploaded successfully',
                }
              : item
          )
        );

        toast.success(`${file.name} uploaded successfully!`);
      } catch (error: any) {
        // Update status to error
        setUploadedFiles((prev) =>
          prev.map((item) =>
            item.file === file
              ? {
                  file,
                  status: 'error',
                  message: error.message || 'Upload failed',
                }
              : item
          )
        );

        toast.error(`Failed to upload ${file.name}`);
      }
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
    },
    maxSize: 10 * 1024 * 1024, // 10MB
    multiple: true,
  });

  const removeFile = (fileToRemove: File) => {
    setUploadedFiles((prev) => prev.filter((item) => item.file !== fileToRemove));
  };

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.9, opacity: 0 }}
          onClick={(e) => e.stopPropagation()}
          className="bg-white rounded-xl shadow-2xl w-full max-w-2xl max-h-[90vh] flex flex-col"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200">
            <h2 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
              <Upload className="w-6 h-6 text-blue-600" />
              Upload Financial Documents
            </h2>
            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
            >
              <X className="w-5 h-5 text-gray-500" />
            </button>
          </div>

          {/* Content */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {/* Info */}
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-sm text-blue-900">
                Upload PDF documents to ask personalized questions about their content.
                Maximum file size: 10MB per file.
              </p>
            </div>

            {/* Dropzone */}
            <div
              {...getRootProps()}
              className={cn(
                'border-2 border-dashed rounded-lg p-12 text-center cursor-pointer',
                'transition-colors',
                isDragActive
                  ? 'border-blue-500 bg-blue-50'
                  : 'border-gray-300 hover:border-blue-400 hover:bg-gray-50'
              )}
            >
              <input {...getInputProps()} />
              <Upload
                className={cn(
                  'w-16 h-16 mx-auto mb-4',
                  isDragActive ? 'text-blue-600' : 'text-gray-400'
                )}
              />
              {isDragActive ? (
                <p className="text-lg font-medium text-blue-600">
                  Drop your PDF files here...
                </p>
              ) : (
                <>
                  <p className="text-lg font-medium text-gray-900 mb-2">
                    Drag & drop PDF files here
                  </p>
                  <p className="text-sm text-gray-500 mb-4">or click to browse</p>
                  <button
                    type="button"
                    className={cn(
                      'inline-flex items-center gap-2 px-6 py-3 rounded-lg',
                      'bg-blue-600 text-white font-medium',
                      'hover:bg-blue-700 transition-colors',
                      'focus:outline-none focus:ring-2 focus:ring-blue-500'
                    )}
                  >
                    <File className="w-4 h-4" />
                    Select Files
                  </button>
                </>
              )}
            </div>

            {/* Uploaded Files List */}
            {uploadedFiles.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-sm font-semibold text-gray-700">
                  Uploaded Files ({uploadedFiles.length})
                </h3>

                {uploadedFiles.map((item, idx) => (
                  <motion.div
                    key={idx}
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className={cn(
                      'flex items-center gap-3 p-4 rounded-lg border-2',
                      item.status === 'success'
                        ? 'border-green-200 bg-green-50'
                        : item.status === 'error'
                        ? 'border-red-200 bg-red-50'
                        : 'border-blue-200 bg-blue-50'
                    )}
                  >
                    {/* Icon */}
                    <div className="flex-shrink-0">
                      {item.status === 'uploading' && (
                        <Loader2 className="w-5 h-5 text-blue-600 animate-spin" />
                      )}
                      {item.status === 'success' && (
                        <CheckCircle className="w-5 h-5 text-green-600" />
                      )}
                      {item.status === 'error' && (
                        <AlertCircle className="w-5 h-5 text-red-600" />
                      )}
                    </div>

                    {/* File Info */}
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-gray-900 truncate">
                        {item.file.name}
                      </p>
                      <p className="text-xs text-gray-500">
                        {(item.file.size / 1024 / 1024).toFixed(2)} MB
                      </p>
                      {item.message && (
                        <p
                          className={cn(
                            'text-xs mt-1',
                            item.status === 'success'
                              ? 'text-green-700'
                              : 'text-red-700'
                          )}
                        >
                          {item.message}
                        </p>
                      )}
                    </div>

                    {/* Remove Button */}
                    <button
                      onClick={() => removeFile(item.file)}
                      className="flex-shrink-0 p-1 rounded hover:bg-white/50 transition-colors"
                    >
                      <X className="w-4 h-4 text-gray-500" />
                    </button>
                  </motion.div>
                ))}
              </div>
            )}

            {/* Tips */}
            <div className="bg-gray-50 rounded-lg p-4 space-y-2">
              <h4 className="text-sm font-semibold text-gray-900">Tips:</h4>
              <ul className="text-xs text-gray-600 space-y-1 list-disc list-inside">
                <li>Upload financial statements, investment reports, or educational PDFs</li>
                <li>Processing usually takes 30-60 seconds per document</li>
                <li>Once processed, you can ask questions about the content</li>
                <li>Documents are private and only visible to you</li>
              </ul>
            </div>
          </div>

          {/* Footer */}
          <div className="flex-shrink-0 p-6 border-t border-gray-200">
            <button
              onClick={onClose}
              className={cn(
                'w-full px-4 py-3 bg-gray-900 text-white font-medium rounded-lg',
                'hover:bg-gray-800 transition-colors',
                'focus:outline-none focus:ring-2 focus:ring-gray-500'
              )}
            >
              Done
            </button>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
};
