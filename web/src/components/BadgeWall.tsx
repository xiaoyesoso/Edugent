interface BadgeDef {
  id: string;
  icon: string;
  desc: string;
}

interface BadgeWallProps {
  badges: string[];
  definitions: BadgeDef[];
  onClose: () => void;
}

export function BadgeWall({ badges, definitions, onClose }: BadgeWallProps) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold text-gray-900">徽章墙</h2>
          <button
            className="text-2xl leading-none text-gray-400 hover:text-gray-600"
            onClick={onClose}
            aria-label="关闭"
          >
            ×
          </button>
        </div>
        <div className="grid grid-cols-3 gap-3">
          {definitions.map((def) => {
            const unlocked = badges.includes(def.id);
            return (
              <div
                key={def.id}
                className={`flex flex-col items-center rounded-xl border p-3 text-center transition ${
                  unlocked
                    ? "border-yellow-300 bg-yellow-50"
                    : "border-gray-200 bg-gray-100 opacity-60 grayscale"
                }`}
              >
                <span className="mb-1 text-3xl">{def.icon}</span>
                <span className="text-xs font-semibold text-gray-800">{def.id}</span>
                <span className="mt-1 text-[10px] text-gray-500">{def.desc}</span>
              </div>
            );
          })}
        </div>
        <button
          className="mt-5 w-full rounded-xl bg-indigo-600 py-2 text-sm font-medium text-white transition hover:bg-indigo-700"
          onClick={onClose}
        >
          继续学习
        </button>
      </div>
    </div>
  );
}
