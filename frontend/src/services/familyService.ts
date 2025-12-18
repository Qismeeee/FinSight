import { FamilyMember } from '@/types';

export const getFamilyMembers = (): FamilyMember[] => {
  return [
    {
      id: '1',
      name: 'Nguyễn Văn A',
      role: 'Bố',
      permission: 'admin',
    },
    {
      id: '2',
      name: 'Trần Thị B',
      role: 'Mẹ',
      permission: 'edit',
    },
    {
      id: '3',
      name: 'Nguyễn Văn C',
      role: 'Con trai',
      permission: 'view',
    },
    {
      id: '4',
      name: 'Nguyễn Văn D',
      role: 'Ông nội',
      permission: 'view',
    },
  ];
};
