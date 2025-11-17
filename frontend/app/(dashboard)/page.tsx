"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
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
import { useToast } from "@/components/ui/use-toast";
import { limitersAPI, Limiter, LimiterStats } from "@/lib/api";
import { Plus, Copy, Trash2, BarChart, CheckCircle2 } from "lucide-react";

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
  const { toast } = useToast();

  useEffect(() => {
    loadLimiters();
  }, []);

  const loadLimiters = async () => {
    try {
      const data = await limitersAPI.list();
      setLimiters(data);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to load limiters",
        variant: "destructive",
      });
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
      toast({
        title: "Success",
        description: "Limiter created successfully",
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to create limiter",
        variant: "destructive",
      });
    }
  };

  const handleDelete = async (id: string, name: string) => {
    try {
      await limitersAPI.delete(id);
      loadLimiters();
      toast({
        title: "Success",
        description: `Limiter "${name}" deleted successfully`,
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to delete limiter",
        variant: "destructive",
      });
    }
  };

  const handleToggle = async (limiter: Limiter) => {
    try {
      await limitersAPI.update(limiter.id, { is_active: !limiter.is_active });
      loadLimiters();
      toast({
        title: "Success",
        description: `Limiter ${limiter.is_active ? "deactivated" : "activated"}`,
      });
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to toggle limiter",
        variant: "destructive",
      });
    }
  };

  const showStats = async (limiter: Limiter) => {
    try {
      const stats = await limitersAPI.getStats(limiter.id);
      setSelectedLimiter(limiter);
      setLimiterStats(stats);
      setStatsDialogOpen(true);
    } catch (error) {
      toast({
        title: "Error",
        description: "Failed to load statistics",
        variant: "destructive",
      });
    }
  };

  const copyEndpoint = (limiterCode: string) => {
    const endpoint = `${window.location.origin}/v1/${limiterCode}`;
    navigator.clipboard.writeText(endpoint);
    toast({
      title: "Copied!",
      description: "Endpoint copied to clipboard",
    });
  };

  if (loading) {
    return (
      <div className="p-6 flex items-center justify-center min-h-[400px]">
        <div className="text-lg text-muted-foreground">Loading limiters...</div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Budget Limiters</h2>
          <p className="text-muted-foreground mt-1">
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
          <DialogContent className="sm:max-w-[500px]">
            <DialogHeader>
              <DialogTitle>Create New Limiter</DialogTitle>
              <DialogDescription>
                Set up a new budget limiter for your API usage
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-4 py-4">
              <div className="space-y-2">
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
              <div className="space-y-2">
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
              <div className="space-y-2">
                <Label htmlFor="period">Period</Label>
                <Select
                  value={formData.period_type}
                  onValueChange={(value) =>
                    setFormData({ ...formData, period_type: value })
                  }
                >
                  <SelectTrigger id="period">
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
              <div className="space-y-2">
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
          <Card key={limiter.id} className="relative">
            <CardHeader>
              <div className="flex justify-between items-start">
                <div className="flex-1">
                  <CardTitle className="text-lg flex items-center gap-2">
                    {limiter.name}
                  </CardTitle>
                  <CardDescription className="mt-1.5">
                    ${limiter.budget_limit.toFixed(2)} / {limiter.period_type}
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={limiter.is_active ? "success" : "secondary"}>
                    {limiter.is_active ? "Active" : "Inactive"}
                  </Badge>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="space-y-2">
                <Label className="text-xs text-muted-foreground">
                  Proxy Endpoint
                </Label>
                <div className="flex items-center gap-2">
                  <code className="text-xs bg-muted p-2 rounded flex-1 truncate block">
                    /v1/{limiter.limiter_code}
                  </code>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => copyEndpoint(limiter.limiter_code)}
                  >
                    <Copy className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2">
                <Label htmlFor={`switch-${limiter.id}`} className="text-sm">
                  Status
                </Label>
                <Switch
                  id={`switch-${limiter.id}`}
                  checked={limiter.is_active}
                  onCheckedChange={() => handleToggle(limiter)}
                />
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
                View Stats
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleDelete(limiter.id, limiter.name)}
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
            <div className="text-center space-y-4">
              <div className="text-4xl">📊</div>
              <div>
                <p className="text-lg font-semibold">No limiters created yet</p>
                <p className="text-sm text-muted-foreground mt-1">
                  Get started by creating your first budget limiter
                </p>
              </div>
              <Button onClick={() => setDialogOpen(true)}>
                <Plus className="mr-2 h-4 w-4" />
                Create Your First Limiter
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <Dialog open={statsDialogOpen} onOpenChange={setStatsDialogOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <BarChart className="h-5 w-5" />
              {selectedLimiter?.name}
            </DialogTitle>
            <DialogDescription>
              Current usage and budget information
            </DialogDescription>
          </DialogHeader>
          {limiterStats && (
            <div className="space-y-6 py-4">
              <div className="grid grid-cols-2 gap-4">
                <Card>
                  <CardHeader className="pb-3">
                    <CardDescription className="text-xs">
                      Current Spend
                    </CardDescription>
                    <CardTitle className="text-2xl">
                      ${limiterStats.current_spend.toFixed(2)}
                    </CardTitle>
                  </CardHeader>
                </Card>
                <Card>
                  <CardHeader className="pb-3">
                    <CardDescription className="text-xs">
                      Budget Limit
                    </CardDescription>
                    <CardTitle className="text-2xl">
                      ${limiterStats.budget_limit.toFixed(2)}
                    </CardTitle>
                  </CardHeader>
                </Card>
                <Card>
                  <CardHeader className="pb-3">
                    <CardDescription className="text-xs">
                      Remaining
                    </CardDescription>
                    <CardTitle className="text-2xl text-green-600">
                      ${limiterStats.remaining_budget.toFixed(2)}
                    </CardTitle>
                  </CardHeader>
                </Card>
                <Card>
                  <CardHeader className="pb-3">
                    <CardDescription className="text-xs">Usage</CardDescription>
                    <CardTitle className="text-2xl">
                      {limiterStats.usage_percentage.toFixed(1)}%
                    </CardTitle>
                  </CardHeader>
                </Card>
              </div>

              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Total Requests</span>
                  <span className="font-semibold">
                    {limiterStats.total_requests.toLocaleString()}
                  </span>
                </div>
                <div className="w-full bg-secondary rounded-full h-3 overflow-hidden">
                  <div
                    className={`h-full transition-all ${
                      limiterStats.usage_percentage >= 90
                        ? "bg-red-500"
                        : limiterStats.usage_percentage >= 70
                        ? "bg-yellow-500"
                        : "bg-green-500"
                    }`}
                    style={{
                      width: `${Math.min(limiterStats.usage_percentage, 100)}%`,
                    }}
                  />
                </div>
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
