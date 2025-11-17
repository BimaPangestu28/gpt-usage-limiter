"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { limitersAPI, Limiter, LimiterStats } from "@/lib/api";
import { Plus, Copy, Trash2, Edit, BarChart, Power } from "lucide-react";

export default function DashboardPage() {
  const [limiters, setLimiters] = useState<Limiter[]>([]);
  const [selectedLimiter, setSelectedLimiter] = useState<Limiter | null>(null);
  const [limiterStats, setLimiterStats] = useState<LimiterStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [statsDialogOpen, setStatsDialogOpen] = useState(false);
  const [formData, setFormData] = useState({
    name: "",
    budget_limit: "",
    period_type: "day",
    base_url: "https://api.openai.com",
  });

  useEffect(() => {
    loadLimiters();
  }, []);

  const loadLimiters = async () => {
    try {
      const data = await limitersAPI.list();
      setLimiters(data);
    } catch (error) {
      console.error("Failed to load limiters:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    try {
      await limitersAPI.create({
        name: formData.name,
        budget_limit: parseFloat(formData.budget_limit),
        period_type: formData.period_type,
        base_url: formData.base_url,
      });
      setDialogOpen(false);
      setFormData({
        name: "",
        budget_limit: "",
        period_type: "day",
        base_url: "https://api.openai.com",
      });
      loadLimiters();
    } catch (error) {
      console.error("Failed to create limiter:", error);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Are you sure you want to delete this limiter?")) return;
    try {
      await limitersAPI.delete(id);
      loadLimiters();
    } catch (error) {
      console.error("Failed to delete limiter:", error);
    }
  };

  const handleToggle = async (limiter: Limiter) => {
    try {
      await limitersAPI.update(limiter.id, { is_active: !limiter.is_active });
      loadLimiters();
    } catch (error) {
      console.error("Failed to toggle limiter:", error);
    }
  };

  const showStats = async (limiter: Limiter) => {
    try {
      const stats = await limitersAPI.getStats(limiter.id);
      setSelectedLimiter(limiter);
      setLimiterStats(stats);
      setStatsDialogOpen(true);
    } catch (error) {
      console.error("Failed to load stats:", error);
    }
  };

  const copyEndpoint = (limiterCode: string) => {
    const endpoint = `${window.location.origin}/v1/${limiterCode}`;
    navigator.clipboard.writeText(endpoint);
    alert("Endpoint copied to clipboard!");
  };

  if (loading) {
    return <div className="p-6">Loading...</div>;
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold">Budget Limiters</h2>
          <p className="text-gray-500 mt-1">
            Manage your OpenAI API budget limiters
          </p>
        </div>
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button>
              <Plus className="mr-2 h-4 w-4" />
              Create Limiter
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Create New Limiter</DialogTitle>
              <DialogDescription>
                Set up a new budget limiter for your API usage
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4">
              <div>
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  placeholder="e.g., Customer A - $20/day"
                  value={formData.name}
                  onChange={(e) =>
                    setFormData({ ...formData, name: e.target.value })
                  }
                />
              </div>
              <div>
                <Label htmlFor="budget">Budget Limit ($)</Label>
                <Input
                  id="budget"
                  type="number"
                  step="0.01"
                  placeholder="20.00"
                  value={formData.budget_limit}
                  onChange={(e) =>
                    setFormData({ ...formData, budget_limit: e.target.value })
                  }
                />
              </div>
              <div>
                <Label htmlFor="period">Period</Label>
                <Select
                  value={formData.period_type}
                  onValueChange={(value) =>
                    setFormData({ ...formData, period_type: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="minute">Minute</SelectItem>
                    <SelectItem value="hour">Hour</SelectItem>
                    <SelectItem value="day">Day</SelectItem>
                    <SelectItem value="week">Week</SelectItem>
                    <SelectItem value="month">Month</SelectItem>
                    <SelectItem value="year">Year</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label htmlFor="base_url">Base URL</Label>
                <Input
                  id="base_url"
                  placeholder="https://api.openai.com"
                  value={formData.base_url}
                  onChange={(e) =>
                    setFormData({ ...formData, base_url: e.target.value })
                  }
                />
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={handleCreate}>Create</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {limiters.map((limiter) => (
          <Card key={limiter.id}>
            <CardHeader>
              <div className="flex justify-between items-start">
                <div className="flex-1">
                  <CardTitle className="text-lg">{limiter.name}</CardTitle>
                  <CardDescription className="mt-1">
                    ${limiter.budget_limit.toFixed(2)} / {limiter.period_type}
                  </CardDescription>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleToggle(limiter)}
                  className={limiter.is_active ? "text-green-600" : "text-gray-400"}
                >
                  <Power className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <div className="space-y-2 text-sm">
                <div>
                  <span className="font-medium">Endpoint:</span>
                  <div className="flex items-center gap-2 mt-1">
                    <code className="text-xs bg-gray-100 dark:bg-gray-800 p-1 rounded flex-1 truncate">
                      /v1/{limiter.limiter_code}
                    </code>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => copyEndpoint(limiter.limiter_code)}
                    >
                      <Copy className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
                <div>
                  <span className="font-medium">Status: </span>
                  <span
                    className={
                      limiter.is_active ? "text-green-600" : "text-gray-400"
                    }
                  >
                    {limiter.is_active ? "Active" : "Inactive"}
                  </span>
                </div>
              </div>
            </CardContent>
            <CardFooter className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                className="flex-1"
                onClick={() => showStats(limiter)}
              >
                <BarChart className="mr-2 h-4 w-4" />
                Stats
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleDelete(limiter.id)}
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </CardFooter>
          </Card>
        ))}
      </div>

      {limiters.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <p className="text-gray-500 mb-4">No limiters created yet</p>
            <Button onClick={() => setDialogOpen(true)}>
              <Plus className="mr-2 h-4 w-4" />
              Create Your First Limiter
            </Button>
          </CardContent>
        </Card>
      )}

      <Dialog open={statsDialogOpen} onOpenChange={setStatsDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{selectedLimiter?.name} - Statistics</DialogTitle>
            <DialogDescription>Current usage and budget information</DialogDescription>
          </DialogHeader>
          {limiterStats && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-sm text-gray-500">Current Spend</p>
                  <p className="text-2xl font-bold">
                    ${limiterStats.current_spend.toFixed(2)}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Budget Limit</p>
                  <p className="text-2xl font-bold">
                    ${limiterStats.budget_limit.toFixed(2)}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Remaining</p>
                  <p className="text-2xl font-bold text-green-600">
                    ${limiterStats.remaining_budget.toFixed(2)}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Usage</p>
                  <p className="text-2xl font-bold">
                    {limiterStats.usage_percentage.toFixed(1)}%
                  </p>
                </div>
              </div>
              <div>
                <p className="text-sm text-gray-500">Total Requests</p>
                <p className="text-xl font-semibold">{limiterStats.total_requests}</p>
              </div>
              <div className="w-full bg-gray-200 rounded-full h-2.5">
                <div
                  className="bg-blue-600 h-2.5 rounded-full"
                  style={{ width: `${Math.min(limiterStats.usage_percentage, 100)}%` }}
                ></div>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button onClick={() => setStatsDialogOpen(false)}>Close</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
