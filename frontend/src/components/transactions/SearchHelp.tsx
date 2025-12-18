import React from 'react';
import { Card, CardContent } from '@/components/ui/card';
import { Info } from 'lucide-react';

export const SearchHelp: React.FC = () => {
  return (
    <Card className="bg-blue-50 dark:bg-blue-950/20 border-blue-200 dark:border-blue-800">
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          <Info className="w-5 h-5 text-blue-600 dark:text-blue-400 flex-shrink-0 mt-0.5" />
          <div className="space-y-2 text-sm">
            <p className="font-medium text-blue-900 dark:text-blue-100">Search Tips:</p>
            <ul className="space-y-1 text-blue-800 dark:text-blue-200">
              <li>• <strong>Exact phrase:</strong> Use quotes <code className="bg-blue-100 dark:bg-blue-900 px-1 rounded">"Starbucks Coffee"</code></li>
              <li>• <strong>Exclude terms:</strong> Use minus <code className="bg-blue-100 dark:bg-blue-900 px-1 rounded">-decaf</code></li>
              <li>• <strong>Combine:</strong> <code className="bg-blue-100 dark:bg-blue-900 px-1 rounded">"Starbucks" -decaf</code> finds Starbucks but excludes decaf</li>
            </ul>
          </div>
        </div>
      </CardContent>
    </Card>
  );
};

