import { CustomerPicker } from "@/components/picker/CustomerPicker";
import { Splash } from "@/components/picker/Splash";

export default function Home() {
  return (
    <div className="screen bg-[#FBF6F9] text-slate-800 dark:bg-[#0F0B12] dark:text-slate-100">
      <CustomerPicker />
      <Splash />
    </div>
  );
}
