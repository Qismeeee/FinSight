/**
 * UserContextPanel - User Profile and Personalization Settings
 * FIXES: Lack of user personalization - allows users to set their context
 */
import React, { useState } from 'react';
import { X, Save, User } from 'lucide-react';
import { cn } from '../../lib/utils';
import { useUserStore } from '../../stores/userStore';
import toast from 'react-hot-toast';

interface UserContextPanelProps {
  onClose: () => void;
}

export const UserContextPanel: React.FC<UserContextPanelProps> = ({ onClose }) => {
  const { userContext, setUserContext } = useUserStore();

  const [age, setAge] = useState(userContext?.age?.toString() || '');
  const [incomeLevel, setIncomeLevel] = useState(userContext?.income_level || '');
  const [investmentExperience, setInvestmentExperience] = useState(
    userContext?.investment_experience || ''
  );

  const handleSave = () => {
    const context = {
      age: age ? parseInt(age) : undefined,
      income_level: incomeLevel || undefined,
      investment_experience: investmentExperience || undefined,
    };

    setUserContext(context);
    toast.success('Profile updated! Responses will be personalized for you.');
  };

  const handleClear = () => {
    setAge('');
    setIncomeLevel('');
    setInvestmentExperience('');
    setUserContext({});
    toast.success('Profile cleared');
  };

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="flex-shrink-0 flex items-center justify-between p-4 border-b border-gray-200">
        <h3 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <User className="w-5 h-5" />
          Your Profile
        </h3>
        <button
          onClick={onClose}
          className="p-1 rounded-lg hover:bg-gray-200 transition-colors"
        >
          <X className="w-5 h-5 text-gray-500" />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
          <p className="text-sm text-blue-800">
            Personalize your experience! Share your profile to get more relevant
            financial advice tailored to your situation.
          </p>
        </div>

        {/* Age */}
        <div>
          <label htmlFor="age" className="block text-sm font-medium text-gray-700 mb-2">
            Age
          </label>
          <input
            type="number"
            id="age"
            min="18"
            max="100"
            value={age}
            onChange={(e) => setAge(e.target.value)}
            placeholder="e.g., 30"
            className={cn(
              'w-full px-3 py-2 border border-gray-300 rounded-lg',
              'focus:ring-2 focus:ring-blue-500 focus:border-blue-500',
              'transition-colors'
            )}
          />
          <p className="text-xs text-gray-500 mt-1">
            Helps tailor advice based on your life stage
          </p>
        </div>

        {/* Income Level */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Income Level
          </label>
          <div className="space-y-2">
            {[
              { value: 'low', label: 'Low (< $40k/year)' },
              { value: 'medium', label: 'Medium ($40k - $100k/year)' },
              { value: 'high', label: 'High (> $100k/year)' },
            ].map((option) => (
              <label
                key={option.value}
                className={cn(
                  'flex items-center p-3 border-2 rounded-lg cursor-pointer',
                  'transition-colors hover:bg-gray-50',
                  incomeLevel === option.value
                    ? 'border-blue-500 bg-blue-50'
                    : 'border-gray-200'
                )}
              >
                <input
                  type="radio"
                  name="incomeLevel"
                  value={option.value}
                  checked={incomeLevel === option.value}
                  onChange={(e) => setIncomeLevel(e.target.value)}
                  className="mr-3"
                />
                <span className="text-sm text-gray-700">{option.label}</span>
              </label>
            ))}
          </div>
        </div>

        {/* Investment Experience */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Investment Experience
          </label>
          <div className="space-y-2">
            {[
              {
                value: 'beginner',
                label: 'Beginner',
                description: 'New to investing',
              },
              {
                value: 'intermediate',
                label: 'Intermediate',
                description: 'Some experience with investments',
              },
              {
                value: 'advanced',
                label: 'Advanced',
                description: 'Experienced investor',
              },
            ].map((option) => (
              <label
                key={option.value}
                className={cn(
                  'flex items-start p-3 border-2 rounded-lg cursor-pointer',
                  'transition-colors hover:bg-gray-50',
                  investmentExperience === option.value
                    ? 'border-blue-500 bg-blue-50'
                    : 'border-gray-200'
                )}
              >
                <input
                  type="radio"
                  name="investmentExperience"
                  value={option.value}
                  checked={investmentExperience === option.value}
                  onChange={(e) => setInvestmentExperience(e.target.value)}
                  className="mr-3 mt-0.5"
                />
                <div>
                  <div className="text-sm font-medium text-gray-900">
                    {option.label}
                  </div>
                  <div className="text-xs text-gray-500">{option.description}</div>
                </div>
              </label>
            ))}
          </div>
        </div>

        {/* Privacy Note */}
        <div className="bg-gray-50 border border-gray-200 rounded-lg p-3">
          <p className="text-xs text-gray-600">
            🔒 Your profile information is only used to personalize responses and
            is never shared with third parties.
          </p>
        </div>
      </div>

      {/* Footer */}
      <div className="flex-shrink-0 p-4 border-t border-gray-200 space-y-2">
        <button
          onClick={handleSave}
          className={cn(
            'w-full inline-flex items-center justify-center gap-2',
            'px-4 py-2.5 bg-blue-600 text-white font-medium rounded-lg',
            'hover:bg-blue-700 transition-colors',
            'focus:outline-none focus:ring-2 focus:ring-blue-500'
          )}
        >
          <Save className="w-4 h-4" />
          Save Profile
        </button>

        <button
          onClick={handleClear}
          className={cn(
            'w-full px-4 py-2 text-gray-700 font-medium rounded-lg',
            'hover:bg-gray-100 transition-colors',
            'focus:outline-none focus:ring-2 focus:ring-gray-500'
          )}
        >
          Clear Profile
        </button>
      </div>
    </div>
  );
};
