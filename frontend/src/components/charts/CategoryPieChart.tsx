import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { CategoryBreakdown } from "../../services/analyticsService";
import { Card } from "../ui/Card";

const COLORS = ["#0f766e", "#0891b2", "#7c3aed", "#dc2626", "#d97706", "#65a30d", "#db2777", "#2563eb"];

interface CategoryPieChartProps {
  data: CategoryBreakdown[];
  loading?: boolean;
}

export function CategoryPieChart({ data, loading }: CategoryPieChartProps) {
  if (loading) {
    return (
      <Card>
        <div className="h-64 animate-pulse rounded-md bg-slate-100" />
      </Card>
    );
  }

  if (data.length === 0) {
    return (
      <Card>
        <h3 className="mb-2 text-sm font-semibold text-slate-600">Category Breakdown</h3>
        <p className="py-12 text-center text-sm text-slate-500">No sales data yet</p>
      </Card>
    );
  }

  return (
    <Card>
      <h3 className="mb-3 text-sm font-semibold text-slate-600">Category Breakdown</h3>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="revenue"
              nameKey="category_name"
              cx="50%"
              cy="50%"
              outerRadius={80}
              innerRadius={40}
              paddingAngle={2}
            >
              {data.map((_, idx) => (
                <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{ fontSize: 13, borderRadius: 8, border: "1px solid #e2e8f0" }}
              formatter={(value: unknown) => {
                const v = typeof value === "number" ? value : Number(value);
                return [`₹${v.toLocaleString("en-IN")}`, "Revenue"];
              }}
            />
            <Legend wrapperStyle={{ fontSize: 11 }} />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
