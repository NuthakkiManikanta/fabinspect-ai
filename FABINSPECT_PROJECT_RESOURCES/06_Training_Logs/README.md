# Training, fitting and saved execution evidence

The Custom CNN and Binary ResNet18 ran three CPU epochs on 4,491 training examples and evaluated 955 development images. See the stored Phase 3 training configuration, recorded losses, supported accuracy fields, run times and checkpoint sizes. Optimisation was AdamW with 16-image batches at learning rates 0.001 and 0.003 respectively. The Custom CNN trained with augmentation. Binary ResNet18 used cached frozen ImageNet features.

The provisional multiclass run retained 241 training and 64 validation images. It reused a frozen ImageNet backbone, extracted original and jittered training embeddings and fit a 512→8 head with weighted cross-entropy. AdamW used learning rate 0.003, batches of 32 feature vectors and 60 epochs. The main log records best epoch 60. Early class results and acceptance coverage refer to provisional validation annotations.

PatchCore, PaDiM and Enhanced PatchCore fitted representations from 4,073 normal reference images each. Per-model fitting measures differ from joint feature extraction wall time. They have no comparable epoch loss series. The authoritative saved logs and metric files support the recorded-duration charts. Contemporaneous training or fitting terminal screenshots were unavailable.
