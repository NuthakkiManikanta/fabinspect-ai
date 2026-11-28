"""Binary image classifiers with one logit per input."""
import torch
from torch import nn
from torchvision.models import ResNet18_Weights, resnet18

WEIGHTS = ResNet18_Weights.IMAGENET1K_V1


class FabricCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, 5, stride=2, padding=2, bias=False),
            nn.BatchNorm2d(16), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1, bias=False),
            nn.BatchNorm2d(32), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1, bias=False),
            nn.BatchNorm2d(64), nn.ReLU(), nn.MaxPool2d(2),
            nn.AdaptiveAvgPool2d((2, 2)),
        )
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.2), nn.Linear(256, 1))

    def forward(self, inputs):
        return self.head(self.features(inputs)).squeeze(1)


class FabricResNet(nn.Module):
    def __init__(self, *, pretrained, fine_tune=False):
        super().__init__()
        self.backbone = resnet18(weights=WEIGHTS if pretrained else None)
        self.backbone.fc = nn.Identity()
        self.backbone.requires_grad_(False)
        self.fine_tune = fine_tune
        if fine_tune:
            self.backbone.layer4.requires_grad_(True)
        self.head = nn.Linear(512, 1)

    def train(self, mode=True):
        super().train(mode)
        self.backbone.eval()
        if mode and self.fine_tune:
            self.backbone.layer4.train()
        return self

    def forward(self, inputs):
        return self.head(self.backbone(inputs)).squeeze(1)


def build_model(name, *, pretrained=True, fine_tune=False):
    if name == "cnn":
        return FabricCNN()
    if name == "resnet18":
        return FabricResNet(pretrained=pretrained, fine_tune=fine_tune)
    raise ValueError(f"Unknown model: {name}")
